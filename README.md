# Finance Planning Agent 💰

A finance planning agent that processes bank statements using LLMs with direct PDF processing capabilities. The agent analyzes monthly bank statements from multiple banks and generates comprehensive financial analysis.

## ✨ Features

- **Direct PDF Processing**: Sends PDFs directly to LLM (no text extraction libraries needed)
- **Multi-Bank Support**: Process statements from multiple banks in one run
- **Transaction Validation**: Automatic checksum validation (opening + credits - debits = closing)
- **Smart Categorization**: AI-powered transaction categorization
- **Comprehensive Analysis**: Income/expense breakdown, savings rate, trends
- **Multiple Output Formats**: JSON analysis and CSV transaction exports

## 🚀 Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure API Key

Copy the example environment file and add your OpenRouter API key:

```bash
cp env.example .env
```

Edit `.env` and add your API key:

```
OPENROUTER_API_KEY=your_api_key_here
OPENROUTER_MODEL=anthropic/claude-sonnet-4-20250514
```

Get your API key from [OpenRouter](https://openrouter.ai/keys).

### 3. Add Bank Statements

Place your PDF statements in the `statements/banks/` directory, organized by bank:

```
statements/
└── banks/
    ├── DBS/
    │   └── statement_nov2024.pdf
    └── UOB/
        └── statement_nov2024.pdf
```

### 4. Run the Agent

```bash
python main.py
```

## 📖 Usage

### Basic Usage

```bash
# Process all statements from default location
python main.py

# Process from custom path
python main.py --path ./my_statements

# Specify output directory
python main.py --output ./my_analysis

# Skip validation (not recommended)
python main.py --no-validate

# Quiet mode (minimal output)
python main.py --quiet
```

### Command Line Options

| Option | Short | Description |
|--------|-------|-------------|
| `--path` | `-p` | Path to statements directory |
| `--output` | `-o` | Output directory (default: `outputs`) |
| `--no-validate` | | Skip checksum validation |
| `--quiet` | `-q` | Minimal output |

## 📊 Output Format

### JSON Analysis (`outputs/analysis_YYYYMMDD_HHMMSS.json`)

```json
{
  "summary": {
    "total_balance": 25430.50,
    "total_income": 8500.00,
    "total_spending": 6234.75,
    "net_cashflow": 2265.25,
    "savings_rate": 26.7,
    "transaction_count": 47,
    "validation_status": "passed"
  },
  "balances_by_bank": {
    "DBS": 15230.00,
    "UOB": 10200.50
  },
  "income_by_category": {
    "Salary": 7500.00,
    "Investment Income": 1000.00
  },
  "spending_by_category": {
    "Groceries": 1200.00,
    "Dining": 890.50,
    "Transportation": 450.00
  },
  "top_spending_categories": [...],
  "transactions": [...],
  "statements_processed": [...]
}
```

### CSV Transactions (`outputs/transactions_YYYYMMDD_HHMMSS.csv`)

All transactions exported with: date, description, debit, credit, balance, category, bank, account.

## 🏷️ Transaction Categories

### Income Categories
- Salary
- Investment Income
- Business Income
- Refund
- Transfer In
- Other Income

### Expense Categories
- Groceries
- Dining
- Transportation
- Utilities
- Shopping
- Healthcare
- Entertainment
- Housing
- Insurance
- Travel
- Education
- Subscription
- Transfer Out
- ATM Withdrawal
- Bank Fees
- Other Expense

## 🔍 Validation Logic

Each statement is validated using checksum verification:

```
opening_balance + sum(credits) - sum(debits) = closing_balance
```

- Tolerance: $0.01 (to handle floating-point precision)
- Warnings are shown but processing continues if validation fails
- Check the `validation_status` field in the output

## 🛠️ Project Structure

```
finance-agent/
├── main.py                      # Main orchestrator
├── requirements.txt             # Dependencies
├── env.example                  # API config template
├── README.md                    # This file
├── src/
│   ├── __init__.py
│   ├── llm_client.py           # OpenRouter API with PDF processing
│   ├── statement_processor.py  # PDF to base64 converter
│   └── financial_analyzer.py   # Analysis and validation
├── statements/                  # Bank statements (git-ignored for privacy)
│   └── banks/
│       ├── DBS/
│       └── UOB/
└── outputs/                     # Generated reports
```

## ⚙️ Configuration

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `OPENROUTER_API_KEY` | Your OpenRouter API key | (required) |
| `OPENROUTER_MODEL` | LLM model to use | `anthropic/claude-sonnet-4-20250514` |
| `OPENROUTER_APP_NAME` | App name for API headers | `Finance-Agent` |
| `OPENROUTER_APP_URL` | App URL for API headers | (empty) |

### Supported Models

Any model on OpenRouter that supports PDF/document processing:
- `anthropic/claude-sonnet-4-20250514` (recommended)
- `anthropic/claude-3.5-sonnet`
- `google/gemini-pro-1.5`

## 💡 Tips

1. **PDF Quality**: Ensure PDFs are clear and not scanned at low quality
2. **File Size**: Max 10MB per PDF (OpenRouter limit)
3. **Statement Format**: Works best with standard bank statement formats
4. **Multiple Months**: Put each month's statement as a separate file
5. **Currency**: Amounts are processed as-is (no currency conversion)

## 🐛 Troubleshooting

### "OPENROUTER_API_KEY not found"
- Ensure `.env` file exists with your API key
- Check the key is not commented out

### "No bank statements found"
- Check the directory structure matches expected format
- Ensure files have `.pdf` or `.csv` extension

### Validation Warnings
- Normal for some bank formats
- Check if opening/closing balances are visible in the PDF
- Some banks may not include all data

### Extraction Errors
- Try a different model
- Ensure the PDF is not password-protected
- Check if the PDF has selectable text

## 📝 License

MIT License - feel free to use and modify.

## 🤝 Contributing

Contributions welcome! Please open an issue or PR.

