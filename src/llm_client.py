"""
LLM Client for OpenRouter API with direct PDF processing.

This module handles communication with the LLM API to extract
transaction data from bank statement PDFs. The PDFs are sent
directly as base64-encoded data, allowing the LLM to process
the visual content without needing text extraction libraries.
"""
import os
import json
import re
from typing import Dict, List, Optional, Any
from pydantic import BaseModel, Field, field_validator
from openai import OpenAI
from dotenv import load_dotenv

# Load environment variables
load_dotenv()


class Transaction(BaseModel):
    """Transaction data model with validation."""
    
    date: str = Field(description="Transaction date in YYYY-MM-DD format")
    description: str = Field(description="Transaction description")
    debit: float = Field(default=0.0, description="Debit amount (outgoing)")
    credit: float = Field(default=0.0, description="Credit amount (incoming)")
    balance: float = Field(description="Balance after transaction")
    category: str = Field(description="Transaction category")
    
    @field_validator('debit', 'credit', 'balance', mode='before')
    @classmethod
    def parse_amount(cls, v):
        """Parse amount strings to float, handling various formats."""
        if isinstance(v, str):
            # Remove currency symbols, commas, and spaces
            cleaned = re.sub(r'[,$\s]', '', v)
            # Handle negative numbers in parentheses
            if cleaned.startswith('(') and cleaned.endswith(')'):
                cleaned = '-' + cleaned[1:-1]
            return float(cleaned) if cleaned else 0.0
        return v if v is not None else 0.0


class StatementData(BaseModel):
    """Complete statement data model with validation."""
    
    bank_name: str = Field(description="Name of the bank")
    account_number: str = Field(description="Masked account number")
    statement_period: str = Field(description="Statement date range")
    opening_balance: float = Field(description="Balance at start of period")
    closing_balance: float = Field(description="Balance at end of period")
    transactions: List[Transaction] = Field(default_factory=list)
    
    @field_validator('opening_balance', 'closing_balance', mode='before')
    @classmethod
    def parse_balance(cls, v):
        """Parse balance strings to float."""
        if isinstance(v, str):
            cleaned = re.sub(r'[,$\s]', '', v)
            return float(cleaned) if cleaned else 0.0
        return v if v is not None else 0.0


class LLMClient:
    """
    Client for extracting financial data from PDFs using LLM.
    
    Uses OpenRouter API to access Claude or other capable models
    that can process PDF documents directly via base64 encoding.
    """
    
    # Standard transaction categories
    CATEGORIES = [
        # Income categories
        "Salary", "Investment Income", "Business Income", "Refund", 
        "Transfer In", "Other Income",
        # Expense categories
        "Groceries", "Dining", "Transportation", "Utilities", "Shopping",
        "Healthcare", "Entertainment", "Housing", "Insurance", "Travel",
        "Education", "Subscription", "Transfer Out", "ATM Withdrawal",
        "Bank Fees", "Other Expense"
    ]
    
    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        """
        Initialize the LLM client.
        
        Args:
            api_key: OpenRouter API key (uses OPENROUTER_API_KEY env var if not provided)
            model: Model identifier (uses OPENROUTER_MODEL env var if not provided)
        """
        self.api_key = api_key or os.getenv("OPENROUTER_API_KEY")
        self.model = model or os.getenv("OPENROUTER_MODEL", "anthropic/claude-3.5-sonnet")
        
        if not self.api_key:
            raise ValueError(
                "OPENROUTER_API_KEY not found. Please set it in your .env file "
                "or pass it directly to LLMClient()"
            )
        
        self.client = OpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=self.api_key,
        )
        
        self.app_name = os.getenv("OPENROUTER_APP_NAME", "Finance-Agent")
        self.app_url = os.getenv("OPENROUTER_APP_URL", "")
    
    def _build_extraction_prompt(self, bank_name: str) -> str:
        """
        Build the prompt for extracting statement data.
        
        Args:
            bank_name: Name of the bank for context
            
        Returns:
            Formatted prompt string
        """
        categories_str = ', '.join(self.CATEGORIES)
        
        return f"""You are a financial data extraction expert. Analyze this bank statement PDF from {bank_name} and extract ALL transaction data.

**IMPORTANT EXTRACTION RULES:**
1. Extract EVERY transaction - do not skip any
2. For each transaction, provide: date, description, debit (outgoing), credit (incoming), balance after transaction
3. Categorize each transaction using ONLY these categories: {categories_str}
4. Extract account information: account number (mask all but last 4 digits as XXXX), statement period
5. Extract opening balance (beginning balance) and closing balance (ending balance)

**DATE FORMAT:**
- Convert all dates to YYYY-MM-DD format
- If year is not shown, infer from statement period

**AMOUNT RULES:**
- Debit = money going OUT of account (withdrawals, payments, fees) - use positive numbers
- Credit = money coming INTO account (deposits, transfers in) - use positive numbers
- Balance = running balance after each transaction
- Use 0.0 for amounts that don't apply (e.g., debit=0.0 for deposits)

**VALIDATION REQUIRED:**
- Verify: opening_balance + sum(credits) - sum(debits) = closing_balance
- If validation fails, recheck your extraction and correct any errors

**OUTPUT FORMAT:**
Return data in this exact JSON structure (no markdown, no explanations, ONLY the JSON):
{{
  "bank_name": "{bank_name}",
  "account_number": "XXXX1234",
  "statement_period": "2024-01-01 to 2024-01-31",
  "opening_balance": 5000.00,
  "closing_balance": 6234.50,
  "transactions": [
    {{
      "date": "2024-01-05",
      "description": "Salary deposit from ABC Corp",
      "debit": 0.00,
      "credit": 7500.00,
      "balance": 12500.00,
      "category": "Salary"
    }},
    {{
      "date": "2024-01-07",
      "description": "Grocery Store - Whole Foods",
      "debit": 125.50,
      "credit": 0.00,
      "balance": 12374.50,
      "category": "Groceries"
    }}
  ]
}}

**CRITICAL:**
- Return ONLY valid JSON, no markdown code blocks, no explanations
- Ensure all numbers are accurate from the statement
- Include ALL transactions, even small ones
- Use the exact category names provided above"""

    def extract_statement_data(
        self, 
        pdf_base64: str, 
        bank_name: str,
        media_type: str = "application/pdf"
    ) -> Dict[str, Any]:
        """
        Extract complete statement data from PDF using direct PDF processing.
        
        CRITICAL: This sends the PDF directly to the LLM as base64,
        allowing the model to visually process the document.
        
        Args:
            pdf_base64: Base64 encoded PDF content
            bank_name: Name of the bank for context
            media_type: MIME type of the document
            
        Returns:
            Dictionary containing extracted statement data
            
        Raises:
            ValueError: If response cannot be parsed
            Exception: If API call fails
        """
        prompt = self._build_extraction_prompt(bank_name)
        
        # Build the message content with document
        content = [
            {
                "type": "file",
                "file": {
                    "filename": f"{bank_name}_statement.pdf",
                    "file_data": f"data:{media_type};base64,{pdf_base64}"
                }
            },
            {
                "type": "text",
                "text": prompt
            }
        ]
        
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "user",
                        "content": content
                    }
                ],
                extra_headers={
                    "HTTP-Referer": self.app_url,
                    "X-Title": self.app_name,
                },
                temperature=0.1,  # Low temperature for consistent extraction
                max_tokens=8192,  # Allow for large statements
            )
            
            # Extract response text
            response_text = response.choices[0].message.content
            
            # Parse and validate JSON
            return self._parse_response(response_text, bank_name)
            
        except Exception as e:
            raise Exception(f"API call failed: {str(e)}")
    
    def _parse_response(self, response_text: str, bank_name: str) -> Dict[str, Any]:
        """
        Parse and clean LLM response into structured data.
        
        Args:
            response_text: Raw response from LLM
            bank_name: Bank name for error context
            
        Returns:
            Parsed dictionary of statement data
            
        Raises:
            ValueError: If JSON parsing fails
        """
        # Clean response - remove markdown code blocks if present
        cleaned = response_text.strip()
        
        # Remove markdown code fences
        if cleaned.startswith("```"):
            # Find the end of the first line (might be ```json or just ```)
            first_newline = cleaned.find('\n')
            if first_newline != -1:
                cleaned = cleaned[first_newline + 1:]
            
            # Remove trailing fence
            if cleaned.endswith("```"):
                cleaned = cleaned[:-3]
            
            cleaned = cleaned.strip()
        
        # Try to find JSON object in the response
        json_match = re.search(r'\{[\s\S]*\}', cleaned)
        if json_match:
            cleaned = json_match.group()
        
        try:
            data = json.loads(cleaned)
            
            # Validate with Pydantic model
            statement = StatementData(**data)
            return statement.model_dump()
            
        except json.JSONDecodeError as e:
            raise ValueError(
                f"Failed to parse JSON response for {bank_name}: {str(e)}\n"
                f"Response preview: {cleaned[:500]}..."
            )
        except Exception as e:
            raise ValueError(
                f"Data validation failed for {bank_name}: {str(e)}"
            )
    
    def categorize_transaction(self, description: str) -> str:
        """
        Use LLM to categorize a single transaction.
        
        Args:
            description: Transaction description text
            
        Returns:
            Category string from CATEGORIES list
        """
        prompt = f"""Categorize this bank transaction into ONE of these categories:
{', '.join(self.CATEGORIES)}

Transaction: {description}

Respond with ONLY the category name, nothing else."""

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=50,
                temperature=0,
            )
            
            category = response.choices[0].message.content.strip()
            
            # Validate category
            if category in self.CATEGORIES:
                return category
            
            # Try to find closest match
            for cat in self.CATEGORIES:
                if cat.lower() in category.lower():
                    return cat
            
            return "Other Expense"
            
        except Exception:
            return "Other Expense"


def main():
    """Test the LLM client."""
    print("Testing LLM Client...")
    
    try:
        client = LLMClient()
        print(f"✅ Client initialized with model: {client.model}")
        
        # Test categorization
        test_descriptions = [
            "NTUC FAIRPRICE",
            "SALARY CREDIT",
            "GRAB TRANSPORT",
            "NETFLIX.COM",
        ]
        
        print("\nTesting transaction categorization:")
        for desc in test_descriptions:
            category = client.categorize_transaction(desc)
            print(f"   '{desc}' -> {category}")
            
    except ValueError as e:
        print(f"❌ Client error: {e}")
    except Exception as e:
        print(f"❌ Unexpected error: {e}")


if __name__ == "__main__":
    main()

