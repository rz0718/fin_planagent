# Cursor Prompt: Finance Planning Agent with Direct PDF Processing

## Project Overview

Build a finance planning agent that processes bank statements using LLMs with direct PDF processing capabilities. The agent should analyze monthly bank statements from multiple banks and generate comprehensive financial analysis.

## Core Requirements

### 1. Project Structure

```
finance-agent/
├── main.py                      # Main orchestrator
├── requirements.txt             # Dependencies
├── .env.example                # API config template
├── README.md                   # Documentation
├── src/
│   ├── __init__.py
│   ├── llm_client.py           # OpenRouter API with direct PDF processing
│   ├── statement_processor.py  # PDF to base64 converter
│   └── financial_analyzer.py   # Analysis and validation
├── bank_statements/            # User uploads PDFs here
│   ├── BankName1/
│   └── BankName2/
└── outputs/                    # Generated reports
```

### 2. Technology Stack

- **Python 3.8+**
- **OpenRouter API** for LLM access (supports Claude, GPT-4, etc.)
- **Base64 encoding** for PDF handling
- **Pydantic** for data validation
- **pandas** for data analysis
- **python-dotenv** for configuration

### 3. Key Feature: Direct PDF Processing

**CRITICAL: Do NOT use PyPDF2 or text extraction libraries. Send PDFs directly to the LLM as base64-encoded data.**

The LLM (Claude 3.5 Sonnet or similar) can natively process PDF documents when sent as base64.

## Implementation Details

### Phase 1: PDF to Base64 Converter

Create `src/statement_processor.py`:

```python
"""
Statement Processor - Converts PDFs and CSVs to base64 for LLM processing
"""
import base64
from pathlib import Path
from typing import Dict, List, Tuple

class StatementProcessor:
    
    @staticmethod
    def encode_pdf_to_base64(file_path: str) -> str:
        """
        Read PDF file and encode to base64 string
        """
        with open(file_path, 'rb') as pdf_file:
            pdf_bytes = pdf_file.read()
            base64_encoded = base64.b64encode(pdf_bytes).decode('utf-8')
        return base64_encoded
    
    @staticmethod
    def get_bank_statements(base_path: str = "bank_statements") -> Dict[str, List[str]]:
        """
        Scan directory and return dict of {bank_name: [file_paths]}
        Support PDF and CSV files
        """
        # Implementation here
        pass
```

### Phase 2: LLM Client with Direct PDF Processing

Create `src/llm_client.py`:

**Key Implementation Points:**

1. **Send PDF as base64** in the API request
2. **Use structured prompts** to get JSON output
3. **Request specific fields**: date, description, debit, credit, balance, category
4. **Include validation instructions** in the prompt

```python
"""
LLM Client for OpenRouter API with direct PDF processing
"""
import os
import json
from openai import OpenAI
from typing import Dict, List, Optional
from pydantic import BaseModel, Field

class Transaction(BaseModel):
    """Transaction data model"""
    date: str = Field(description="Transaction date in YYYY-MM-DD format")
    description: str = Field(description="Transaction description")
    debit: float = Field(default=0.0, description="Debit amount (outgoing)")
    credit: float = Field(default=0.0, description="Credit amount (incoming)")
    balance: float = Field(description="Balance after transaction")
    category: str = Field(description="Transaction category")

class StatementData(BaseModel):
    """Complete statement data model"""
    bank_name: str
    account_number: str
    statement_period: str
    opening_balance: float
    closing_balance: float
    transactions: List[Transaction]

class LLMClient:
    
    CATEGORIES = [
        # Income
        "Salary", "Investment Income", "Business Income", "Other Income",
        # Expenses
        "Groceries", "Dining", "Transportation", "Utilities", "Shopping",
        "Healthcare", "Entertainment", "Housing", "Insurance", "Travel",
        "Education", "Other Expense"
    ]
    
    def __init__(self):
        self.api_key = os.getenv("OPENROUTER_API_KEY")
        self.model = os.getenv("OPENROUTER_MODEL", "anthropic/claude-3.5-sonnet")
        
        if not self.api_key:
            raise ValueError("OPENROUTER_API_KEY not found")
        
        self.client = OpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=self.api_key,
        )
    
    def extract_statement_data(self, pdf_base64: str, bank_name: str) -> Dict:
        """
        Extract complete statement data from PDF using direct PDF processing
        
        CRITICAL: This sends the PDF directly to the LLM as base64
        """
        
        prompt = f"""You are a financial data extraction expert. Analyze this bank statement PDF from {bank_name} and extract ALL transaction data.

**IMPORTANT EXTRACTION RULES:**
1. Extract EVERY transaction - do not skip any
2. For each transaction, provide: date, description, debit (outgoing), credit (incoming), balance after transaction
3. Categorize each transaction using these categories: {', '.join(self.CATEGORIES)}
4. Extract account information: account number, statement period
5. Extract opening balance and closing balance

**VALIDATION REQUIRED:**
- Verify: opening_balance + sum(credits) - sum(debits) = closing_balance
- If validation fails, recheck your extraction

**OUTPUT FORMAT:**
Return data in this exact JSON structure:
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

**IMPORTANT:** 
- Return ONLY the JSON, no markdown formatting, no explanations
- Debit = money out (positive number)
- Credit = money in (positive number)  
- Balance = running balance after each transaction
- Ensure all numbers are accurate from the statement"""

        # Send PDF as base64 via API
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "document",
                            "source": {
                                "type": "base64",
                                "media_type": "application/pdf",
                                "data": pdf_base64
                            }
                        },
                        {
                            "type": "text",
                            "text": prompt
                        }
                    ]
                }
            ],
            extra_headers={
                "HTTP-Referer": os.getenv("OPENROUTER_APP_URL", ""),
                "X-Title": os.getenv("OPENROUTER_APP_NAME", "Finance-Agent"),
            }
        )
        
        # Parse response
        response_text = response.choices[0].message.content
        
        # Clean response (remove markdown if present)
        cleaned = response_text.strip()
        if cleaned.startswith("```"):
            lines = cleaned.split("\n")
            cleaned = "\n".join([l for l in lines if not l.strip().startswith("```")])
        
        return json.loads(cleaned)
```

### Phase 3: Financial Analyzer with Validation

Create `src/financial_analyzer.py`:

**Key Features:**
1. **Validate each statement** using checksums
2. **Aggregate data** across multiple banks
3. **Generate comprehensive analysis**
4. **Flag validation errors**

```python
"""
Financial Analyzer with transaction validation
"""
import json
from typing import Dict, List, Any
from datetime import datetime

class ValidationError(Exception):
    """Raised when statement validation fails"""
    pass

class FinancialAnalyzer:
    
    def __init__(self):
        self.statements = []
        self.validation_errors = []
    
    def validate_statement(self, statement_data: Dict) -> bool:
        """
        Validate statement using checksum:
        opening_balance + sum(credits) - sum(debits) = closing_balance
        
        Returns True if valid, False otherwise
        """
        opening = statement_data['opening_balance']
        closing = statement_data['closing_balance']
        
        total_credits = sum(t['credit'] for t in statement_data['transactions'])
        total_debits = sum(t['debit'] for t in statement_data['transactions'])
        
        calculated_closing = opening + total_credits - total_debits
        
        # Allow small floating point differences (within $0.01)
        is_valid = abs(calculated_closing - closing) < 0.01
        
        if not is_valid:
            error_msg = f"""
            Validation Failed for {statement_data['bank_name']}:
            - Opening Balance: ${opening:,.2f}
            - Total Credits: ${total_credits:,.2f}
            - Total Debits: ${total_debits:,.2f}
            - Calculated Closing: ${calculated_closing:,.2f}
            - Stated Closing: ${closing:,.2f}
            - Difference: ${abs(calculated_closing - closing):,.2f}
            """
            self.validation_errors.append(error_msg)
        
        return is_valid
    
    def add_statement(self, statement_data: Dict, validate: bool = True):
        """
        Add a statement to the analyzer
        Optionally validate before adding
        """
        if validate:
            if not self.validate_statement(statement_data):
                print(f"⚠️  Warning: Validation failed for {statement_data['bank_name']}")
                print("    Continuing anyway, but check the data carefully.")
        
        self.statements.append(statement_data)
    
    def generate_analysis(self) -> Dict[str, Any]:
        """
        Generate comprehensive financial analysis
        """
        if not self.statements:
            return {"error": "No statements to analyze"}
        
        # Aggregate all transactions
        all_transactions = []
        total_balance = 0
        balances_by_bank = {}
        
        for statement in self.statements:
            bank_name = statement['bank_name']
            balances_by_bank[bank_name] = statement['closing_balance']
            total_balance += statement['closing_balance']
            
            for transaction in statement['transactions']:
                transaction['bank'] = bank_name
                transaction['account'] = statement['account_number']
                all_transactions.append(transaction)
        
        # Calculate income and spending
        total_income = sum(t['credit'] for t in all_transactions)
        total_spending = sum(t['debit'] for t in all_transactions)
        net_cashflow = total_income - total_spending
        
        # Category breakdown
        income_by_category = {}
        spending_by_category = {}
        
        for t in all_transactions:
            category = t['category']
            if t['credit'] > 0:
                income_by_category[category] = income_by_category.get(category, 0) + t['credit']
            if t['debit'] > 0:
                spending_by_category[category] = spending_by_category.get(category, 0) + t['debit']
        
        analysis = {
            "summary": {
                "total_balance": round(total_balance, 2),
                "total_income": round(total_income, 2),
                "total_spending": round(total_spending, 2),
                "net_cashflow": round(net_cashflow, 2),
                "transaction_count": len(all_transactions),
                "validation_status": "passed" if not self.validation_errors else "failed"
            },
            "balances_by_bank": {k: round(v, 2) for k, v in balances_by_bank.items()},
            "income_by_category": {k: round(v, 2) for k, v in income_by_category.items()},
            "spending_by_category": {k: round(v, 2) for k, v in spending_by_category.items()},
            "transactions": all_transactions,
            "statements_processed": [
                {
                    "bank": s['bank_name'],
                    "account": s['account_number'],
                    "period": s['statement_period'],
                    "transactions": len(s['transactions'])
                }
                for s in self.statements
            ]
        }
        
        if self.validation_errors:
            analysis['validation_errors'] = self.validation_errors
        
        return analysis
    
    def print_summary(self):
        """Print formatted summary with validation status"""
        analysis = self.generate_analysis()
        
        # ... (similar to before, but add validation status)
        
        if self.validation_errors:
            print("\n⚠️  VALIDATION ERRORS:")
            for error in self.validation_errors:
                print(error)
```

### Phase 4: Main Orchestrator

Create `main.py`:

```python
"""
Finance Planning Agent - Main Script with Direct PDF Processing
"""
import os
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from llm_client import LLMClient
from statement_processor import StatementProcessor
from financial_analyzer import FinancialAnalyzer

def main():
    print("="*60)
    print("FINANCE PLANNING AGENT")
    print("Direct PDF Processing with Validation")
    print("="*60)
    
    # Initialize
    llm_client = LLMClient()
    processor = StatementProcessor()
    analyzer = FinancialAnalyzer()
    
    # Get bank statements
    bank_statements = processor.get_bank_statements("bank_statements")
    
    if not bank_statements:
        print("❌ No bank statements found!")
        return
    
    print(f"✅ Found statements from {len(bank_statements)} bank(s)")
    
    # Process each bank
    for bank_name, statement_files in bank_statements.items():
        print(f"\n🏦 Processing {bank_name}...")
        
        for statement_path in statement_files:
            print(f"   📄 {Path(statement_path).name}")
            
            # Convert PDF to base64
            pdf_base64 = processor.encode_pdf_to_base64(statement_path)
            
            # Extract data using LLM with direct PDF processing
            print(f"   🤖 Extracting data with LLM...")
            statement_data = llm_client.extract_statement_data(pdf_base64, bank_name)
            
            # Add to analyzer (with validation)
            print(f"   ✅ Validating transactions...")
            analyzer.add_statement(statement_data, validate=True)
    
    # Generate and save analysis
    print("\n📊 Generating analysis...")
    
    Path("outputs").mkdir(exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = f"outputs/analysis_{timestamp}.json"
    
    analysis = analyzer.generate_analysis()
    
    with open(output_file, 'w') as f:
        json.dump(analysis, f, indent=2)
    
    analyzer.print_summary()
    
    print(f"\n✅ Analysis saved to: {output_file}")

if __name__ == "__main__":
    main()
```

## Requirements File

Create `requirements.txt`:
```
openai>=1.12.0
python-dotenv>=1.0.0
pydantic>=2.0.0
pandas>=2.0.0
```

## Environment Configuration

Create `.env.example`:
```
OPENROUTER_API_KEY=your_api_key_here
OPENROUTER_MODEL=anthropic/claude-3.5-sonnet
OPENROUTER_APP_NAME=Finance-Agent
OPENROUTER_APP_URL=https://github.com/yourusername/finance-agent
```

## Critical Success Factors

### 1. Direct PDF Processing
- ✅ Send PDFs as base64 to LLM
- ✅ NO text extraction with PyPDF2
- ✅ Let Claude's native PDF processing handle it

### 2. Structured Output
- ✅ Request specific JSON format
- ✅ Include clear field definitions
- ✅ Use Pydantic models for validation

### 3. Transaction Validation
- ✅ Implement checksum: opening + credits - debits = closing
- ✅ Flag discrepancies (tolerance: $0.01)
- ✅ Continue processing with warnings if validation fails

### 4. Error Handling
- ✅ Handle API failures gracefully
- ✅ Validate JSON parsing
- ✅ Log validation errors
- ✅ Provide clear error messages

## Testing Strategy

1. **Unit Tests**: Test each component independently
2. **Integration Tests**: Test full pipeline
3. **Validation Tests**: Test checksum logic with known data
4. **Edge Cases**: 
   - Empty statements
   - Missing balances
   - Malformed PDFs
   - Large statements (100+ transactions)

## Expected Output Format

```json
{
  "summary": {
    "total_balance": 25430.50,
    "total_income": 8500.00,
    "total_spending": 6234.75,
    "net_cashflow": 2265.25,
    "transaction_count": 47,
    "validation_status": "passed"
  },
  "balances_by_bank": {
    "Chase": 15230.00,
    "BofA": 10200.50
  },
  "income_by_category": {
    "Salary": 7500.00,
    "Investment Income": 1000.00
  },
  "spending_by_category": {
    "Groceries": 1200.00,
    "Dining": 890.50
  },
  "transactions": [...],
  "statements_processed": [
    {
      "bank": "Chase",
      "account": "XXXX1234",
      "period": "2024-01-01 to 2024-01-31",
      "transactions": 23
    }
  ]
}
```

## Performance Considerations

- **API Costs**: ~$0.05-0.15 per statement (Claude Sonnet)
- **Processing Time**: ~10-20 seconds per statement
- **File Size Limits**: Max 10MB per PDF (OpenRouter limit)
- **Rate Limits**: Respect OpenRouter's rate limits

## Future Enhancements

1. **Multi-month comparison**
2. **Budget vs actual tracking**
3. **Automated email reports**
4. **Web dashboard**
5. **Receipt OCR integration**
6. **Investment portfolio tracking**

## Documentation Requirements

Create comprehensive README.md covering:
- Setup instructions
- API configuration
- Usage examples
- Validation logic explanation
- Troubleshooting guide
- Category customization

## Success Criteria

✅ **Accurate Extraction**: >95% of transactions extracted correctly
✅ **Validation**: All statements pass checksum validation
✅ **Performance**: Process 5 statements in <2 minutes
✅ **User-Friendly**: Clear error messages and helpful output
✅ **Extensible**: Easy to add new features

## Additional Notes for Cursor

- Use type hints throughout
- Add docstrings to all functions
- Implement proper error handling
- Follow PEP 8 style guidelines
- Make code modular and testable
- Add comments for complex logic
- Prioritize code readability

## Final Checklist

- [ ] Direct PDF processing implemented (no PyPDF2)
- [ ] Structured JSON output with all required fields
- [ ] Checksum validation working correctly
- [ ] Multi-bank support functional
- [ ] Error handling comprehensive
- [ ] Output format matches specification
- [ ] Documentation complete
- [ ] Example data included
- [ ] All dependencies listed
- [ ] Code is clean and well-commented

---

**Start implementing this in Cursor by creating each file step-by-step, testing as you go!**
