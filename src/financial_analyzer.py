"""
Financial Analyzer with transaction validation and comprehensive analysis.

This module validates extracted statement data using checksum verification
and generates aggregated financial analysis across multiple bank accounts.
"""
import json
from typing import Dict, List, Any, Optional
from datetime import datetime
from collections import defaultdict


class ValidationError(Exception):
    """Raised when statement validation fails."""
    pass


class FinancialAnalyzer:
    """
    Analyzes and validates financial data from multiple bank statements.
    
    Features:
    - Checksum validation for each statement
    - Aggregation across multiple accounts
    - Category-based spending analysis
    - Income vs expense tracking
    """
    
    def __init__(self, tolerance: float = 0.01):
        """
        Initialize the analyzer.
        
        Args:
            tolerance: Acceptable difference for balance validation (default: $0.01)
        """
        self.statements: List[Dict[str, Any]] = []
        self.validation_errors: List[str] = []
        self.tolerance = tolerance
    
    def validate_statement(self, statement_data: Dict[str, Any]) -> bool:
        """
        Validate statement using checksum calculation.
        
        Verifies: opening_balance + sum(credits) - sum(debits) = closing_balance
        
        Args:
            statement_data: Dictionary containing statement information
            
        Returns:
            True if validation passes, False otherwise
        """
        try:
            opening = float(statement_data.get('opening_balance', 0))
            closing = float(statement_data.get('closing_balance', 0))
            transactions = statement_data.get('transactions', [])
            
            total_credits = sum(
                float(t.get('credit', 0)) for t in transactions
            )
            total_debits = sum(
                float(t.get('debit', 0)) for t in transactions
            )
            
            calculated_closing = opening + total_credits - total_debits
            difference = abs(calculated_closing - closing)
            
            is_valid = difference <= self.tolerance
            
            if not is_valid:
                bank_name = statement_data.get('bank_name', 'Unknown')
                error_msg = f"""
Validation Failed for {bank_name}:
  - Opening Balance: ${opening:,.2f}
  - Total Credits:   ${total_credits:,.2f}
  - Total Debits:    ${total_debits:,.2f}
  - Calculated Closing: ${calculated_closing:,.2f}
  - Stated Closing:     ${closing:,.2f}
  - Difference:         ${difference:,.2f}
"""
                self.validation_errors.append(error_msg)
            
            return is_valid
            
        except Exception as e:
            error_msg = f"Validation error for {statement_data.get('bank_name', 'Unknown')}: {str(e)}"
            self.validation_errors.append(error_msg)
            return False
    
    def add_statement(
        self, 
        statement_data: Dict[str, Any], 
        validate: bool = True
    ) -> bool:
        """
        Add a statement to the analyzer.
        
        Args:
            statement_data: Dictionary containing statement information
            validate: Whether to validate before adding
            
        Returns:
            True if added successfully (validation passed or skipped)
        """
        if validate:
            is_valid = self.validate_statement(statement_data)
            if not is_valid:
                bank_name = statement_data.get('bank_name', 'Unknown')
                print(f"⚠️  Warning: Validation failed for {bank_name}")
                print("    Continuing anyway, but check the data carefully.")
        
        self.statements.append(statement_data)
        return True
    
    def generate_analysis(self) -> Dict[str, Any]:
        """
        Generate comprehensive financial analysis from all statements.
        
        Returns:
            Dictionary containing:
            - summary: Overall financial metrics
            - balances_by_bank: Closing balance per bank
            - income_by_category: Income breakdown
            - spending_by_category: Expense breakdown
            - transactions: All transactions with bank info
            - statements_processed: Summary of processed statements
        """
        if not self.statements:
            return {"error": "No statements to analyze"}
        
        # Initialize aggregation containers
        all_transactions: List[Dict[str, Any]] = []
        total_balance = 0.0
        balances_by_bank: Dict[str, float] = {}
        income_by_category: Dict[str, float] = defaultdict(float)
        spending_by_category: Dict[str, float] = defaultdict(float)
        
        # Process each statement
        for statement in self.statements:
            bank_name = statement.get('bank_name', 'Unknown')
            closing_balance = float(statement.get('closing_balance', 0))
            
            # Track balance by bank (use latest if multiple statements)
            balances_by_bank[bank_name] = closing_balance
            
            # Process transactions
            for transaction in statement.get('transactions', []):
                # Add bank context to transaction
                enriched_transaction = {
                    **transaction,
                    'bank': bank_name,
                    'account': statement.get('account_number', 'Unknown')
                }
                all_transactions.append(enriched_transaction)
                
                # Categorize income and spending
                category = transaction.get('category', 'Other')
                credit = float(transaction.get('credit', 0))
                debit = float(transaction.get('debit', 0))
                
                if credit > 0:
                    income_by_category[category] += credit
                if debit > 0:
                    spending_by_category[category] += debit
        
        # Calculate totals
        total_balance = sum(balances_by_bank.values())
        total_income = sum(income_by_category.values())
        total_spending = sum(spending_by_category.values())
        net_cashflow = total_income - total_spending
        
        # Sort transactions by date
        all_transactions.sort(
            key=lambda t: t.get('date', ''),
            reverse=True  # Most recent first
        )
        
        # Build analysis result
        analysis = {
            "summary": {
                "total_balance": round(total_balance, 2),
                "total_income": round(total_income, 2),
                "total_spending": round(total_spending, 2),
                "net_cashflow": round(net_cashflow, 2),
                "savings_rate": round(
                    (net_cashflow / total_income * 100) if total_income > 0 else 0, 
                    1
                ),
                "transaction_count": len(all_transactions),
                "validation_status": "passed" if not self.validation_errors else "warnings"
            },
            "balances_by_bank": {
                k: round(v, 2) for k, v in sorted(balances_by_bank.items())
            },
            "income_by_category": {
                k: round(v, 2) 
                for k, v in sorted(
                    income_by_category.items(), 
                    key=lambda x: x[1], 
                    reverse=True
                )
            },
            "spending_by_category": {
                k: round(v, 2) 
                for k, v in sorted(
                    spending_by_category.items(), 
                    key=lambda x: x[1], 
                    reverse=True
                )
            },
            "top_spending_categories": self._get_top_categories(spending_by_category, 5),
            "transactions": all_transactions,
            "statements_processed": [
                {
                    "bank": s.get('bank_name', 'Unknown'),
                    "account": s.get('account_number', 'Unknown'),
                    "period": s.get('statement_period', 'Unknown'),
                    "transactions": len(s.get('transactions', []))
                }
                for s in self.statements
            ],
            "generated_at": datetime.now().isoformat()
        }
        
        # Include validation errors if any
        if self.validation_errors:
            analysis['validation_errors'] = self.validation_errors
        
        return analysis
    
    def _get_top_categories(
        self, 
        category_data: Dict[str, float], 
        limit: int = 5
    ) -> List[Dict[str, Any]]:
        """
        Get top spending/income categories with percentages.
        
        Args:
            category_data: Dictionary of category -> amount
            limit: Number of top categories to return
            
        Returns:
            List of category info with amounts and percentages
        """
        total = sum(category_data.values())
        if total == 0:
            return []
        
        sorted_categories = sorted(
            category_data.items(), 
            key=lambda x: x[1], 
            reverse=True
        )[:limit]
        
        return [
            {
                "category": cat,
                "amount": round(amt, 2),
                "percentage": round(amt / total * 100, 1)
            }
            for cat, amt in sorted_categories
        ]
    
    def get_monthly_trend(self) -> Dict[str, Dict[str, float]]:
        """
        Calculate monthly income/spending trends.
        
        Returns:
            Dictionary of month -> {income, spending, net}
        """
        monthly_data: Dict[str, Dict[str, float]] = defaultdict(
            lambda: {'income': 0.0, 'spending': 0.0}
        )
        
        for statement in self.statements:
            for transaction in statement.get('transactions', []):
                date_str = transaction.get('date', '')
                if len(date_str) >= 7:  # YYYY-MM format
                    month = date_str[:7]
                    monthly_data[month]['income'] += float(
                        transaction.get('credit', 0)
                    )
                    monthly_data[month]['spending'] += float(
                        transaction.get('debit', 0)
                    )
        
        # Calculate net for each month
        result = {}
        for month, data in sorted(monthly_data.items()):
            result[month] = {
                'income': round(data['income'], 2),
                'spending': round(data['spending'], 2),
                'net': round(data['income'] - data['spending'], 2)
            }
        
        return result
    
    def print_summary(self):
        """Print formatted summary to console with validation status."""
        analysis = self.generate_analysis()
        
        if 'error' in analysis:
            print(f"❌ {analysis['error']}")
            return
        
        summary = analysis['summary']
        
        print("\n" + "=" * 60)
        print("📊 FINANCIAL SUMMARY")
        print("=" * 60)
        
        # Validation status
        if summary['validation_status'] == 'passed':
            print("✅ All statements validated successfully")
        else:
            print("⚠️  Some statements have validation warnings")
        
        print(f"\n💰 Total Balance: ${summary['total_balance']:,.2f}")
        print(f"\n📈 Cash Flow:")
        print(f"   Income:   ${summary['total_income']:,.2f}")
        print(f"   Spending: ${summary['total_spending']:,.2f}")
        print(f"   Net:      ${summary['net_cashflow']:,.2f}")
        print(f"   Savings Rate: {summary['savings_rate']}%")
        
        print(f"\n🏦 Balances by Bank:")
        for bank, balance in analysis['balances_by_bank'].items():
            print(f"   {bank}: ${balance:,.2f}")
        
        print(f"\n📥 Income by Category:")
        for category, amount in list(analysis['income_by_category'].items())[:5]:
            print(f"   {category}: ${amount:,.2f}")
        
        print(f"\n📤 Top Spending Categories:")
        for item in analysis['top_spending_categories']:
            print(f"   {item['category']}: ${item['amount']:,.2f} ({item['percentage']}%)")
        
        print(f"\n📋 Statements Processed: {len(analysis['statements_processed'])}")
        for stmt in analysis['statements_processed']:
            print(f"   • {stmt['bank']} ({stmt['account']}): {stmt['transactions']} transactions")
        
        # Print validation errors if any
        if self.validation_errors:
            print("\n⚠️  VALIDATION WARNINGS:")
            for error in self.validation_errors:
                print(error)
        
        print("\n" + "=" * 60)
    
    def export_to_json(self, filepath: str) -> str:
        """
        Export analysis to JSON file.
        
        Args:
            filepath: Output file path
            
        Returns:
            Path to the created file
        """
        analysis = self.generate_analysis()
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(analysis, f, indent=2, ensure_ascii=False)
        
        return filepath
    
    def export_transactions_csv(self, filepath: str) -> str:
        """
        Export all transactions to CSV file.
        
        Args:
            filepath: Output file path
            
        Returns:
            Path to the created file
        """
        import csv
        
        analysis = self.generate_analysis()
        transactions = analysis.get('transactions', [])
        
        if not transactions:
            raise ValueError("No transactions to export")
        
        # Define CSV columns
        fieldnames = [
            'date', 'description', 'debit', 'credit', 'balance',
            'category', 'bank', 'account'
        ]
        
        with open(filepath, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            
            for txn in transactions:
                row = {field: txn.get(field, '') for field in fieldnames}
                writer.writerow(row)
        
        return filepath


def main():
    """Test the FinancialAnalyzer with sample data."""
    print("Testing Financial Analyzer...")
    
    # Sample statement data
    sample_statement = {
        "bank_name": "Test Bank",
        "account_number": "XXXX1234",
        "statement_period": "2024-01-01 to 2024-01-31",
        "opening_balance": 5000.00,
        "closing_balance": 5850.00,
        "transactions": [
            {
                "date": "2024-01-05",
                "description": "Salary Credit",
                "debit": 0.00,
                "credit": 3000.00,
                "balance": 8000.00,
                "category": "Salary"
            },
            {
                "date": "2024-01-10",
                "description": "Grocery Shopping",
                "debit": 150.00,
                "credit": 0.00,
                "balance": 7850.00,
                "category": "Groceries"
            },
            {
                "date": "2024-01-15",
                "description": "Utility Bill",
                "debit": 200.00,
                "credit": 0.00,
                "balance": 7650.00,
                "category": "Utilities"
            },
            {
                "date": "2024-01-20",
                "description": "Restaurant",
                "debit": 80.00,
                "credit": 0.00,
                "balance": 7570.00,
                "category": "Dining"
            },
            {
                "date": "2024-01-25",
                "description": "Transfer Out",
                "debit": 1720.00,
                "credit": 0.00,
                "balance": 5850.00,
                "category": "Transfer Out"
            }
        ]
    }
    
    analyzer = FinancialAnalyzer()
    analyzer.add_statement(sample_statement, validate=True)
    analyzer.print_summary()


if __name__ == "__main__":
    main()

