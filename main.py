#!/usr/bin/env python3
"""
Finance Planning Agent - Main Orchestrator

This script coordinates the extraction and analysis of bank statements
using direct PDF processing via LLM. It processes statements from
multiple banks and generates comprehensive financial analysis.

Usage:
    python main.py                    # Process all statements in default locations
    python main.py --path /custom/path  # Process statements from custom path
    python main.py --help             # Show help
"""
import os
import sys
import json
import argparse
from datetime import datetime
from pathlib import Path

# Add src to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

from llm_client import LLMClient
from statement_processor import StatementProcessor
from financial_analyzer import FinancialAnalyzer


def find_statements_directory() -> str:
    """
    Find the directory containing bank statements.
    
    Checks multiple possible locations in order of preference.
    
    Returns:
        Path to the statements directory
        
    Raises:
        FileNotFoundError: If no statements directory is found
    """
    possible_paths = [
        'statements/banks',
        'statements',
    ]
    
    for path in possible_paths:
        if Path(path).exists():
            return path
    
    raise FileNotFoundError(
        "No bank statements directory found. Expected one of: "
        f"{', '.join(possible_paths)}"
    )


def process_statements(
    statements_path: str,
    output_dir: str = "outputs",
    validate: bool = True,
    verbose: bool = True
) -> dict:
    """
    Process all bank statements and generate analysis.
    
    Args:
        statements_path: Path to directory containing bank statement folders
        output_dir: Directory for output files
        validate: Whether to validate statement data
        verbose: Whether to print progress messages
        
    Returns:
        Dictionary containing the analysis results
    """
    if verbose:
        print("=" * 60)
        print("🏦 FINANCE PLANNING AGENT")
        print("   Direct PDF Processing with Validation")
        print("=" * 60)
    
    # Initialize components
    try:
        llm_client = LLMClient()
        if verbose:
            print(f"\n✅ LLM Client initialized (model: {llm_client.model})")
    except ValueError as e:
        print(f"\n❌ Failed to initialize LLM client: {e}")
        print("\n💡 Make sure you have set OPENROUTER_API_KEY in your .env file")
        print("   Copy env.example to .env and add your API key")
        sys.exit(1)
    
    processor = StatementProcessor()
    analyzer = FinancialAnalyzer()
    
    # Discover bank statements
    if verbose:
        print(f"\n📂 Scanning for statements in: {statements_path}")
    
    bank_statements = processor.get_bank_statements(statements_path)
    
    if not bank_statements:
        print("\n❌ No bank statements found!")
        print(f"   Please add PDF or CSV files to: {statements_path}/")
        print("   Expected structure: {statements_path}/BankName/statement.pdf")
        return {"error": "No statements found"}
    
    # Count total files
    total_files = sum(len(files) for files in bank_statements.values())
    if verbose:
        print(f"✅ Found {total_files} statement(s) from {len(bank_statements)} bank(s)")
    
    # Process each bank's statements
    processed_count = 0
    errors = []
    
    for bank_name, statement_files in bank_statements.items():
        if verbose:
            print(f"\n🏦 Processing {bank_name}...")
        
        for statement_path in statement_files:
            file_name = Path(statement_path).name
            
            if verbose:
                print(f"   📄 {file_name}")
            
            try:
                # Get file info
                file_info = processor.get_file_info(statement_path)
                
                if file_info['size_mb'] > 10:
                    print(f"   ⚠️  File too large ({file_info['size_mb']} MB), skipping")
                    continue
                
                # Encode file to base64
                pdf_base64, media_type = processor.encode_file(statement_path)
                
                if verbose:
                    print(f"   🤖 Extracting data with LLM...")
                
                # Extract data using LLM
                statement_data = llm_client.extract_statement_data(
                    pdf_base64, 
                    bank_name,
                    media_type
                )
                
                # Add source file info
                statement_data['source_file'] = file_name
                
                if verbose:
                    txn_count = len(statement_data.get('transactions', []))
                    print(f"   ✅ Extracted {txn_count} transactions")
                
                # Add to analyzer (with validation)
                if verbose:
                    print(f"   🔍 Validating data...")
                
                analyzer.add_statement(statement_data, validate=validate)
                processed_count += 1
                
            except Exception as e:
                error_msg = f"Error processing {file_name}: {str(e)}"
                errors.append(error_msg)
                print(f"   ❌ {error_msg}")
    
    if processed_count == 0:
        print("\n❌ No statements were successfully processed")
        return {"error": "Processing failed", "errors": errors}
    
    # Generate analysis
    if verbose:
        print(f"\n📊 Generating analysis...")
    
    analysis = analyzer.generate_analysis()
    
    # Add processing metadata
    analysis['metadata'] = {
        'processed_at': datetime.now().isoformat(),
        'statements_found': total_files,
        'statements_processed': processed_count,
        'banks_found': len(bank_statements),
        'source_path': str(statements_path)
    }
    
    if errors:
        analysis['processing_errors'] = errors
    
    # Save analysis to file
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    # Save JSON analysis
    json_output = Path(output_dir) / f"analysis_{timestamp}.json"
    with open(json_output, 'w', encoding='utf-8') as f:
        json.dump(analysis, f, indent=2, ensure_ascii=False)
    
    # Save transactions CSV
    try:
        csv_output = Path(output_dir) / f"transactions_{timestamp}.csv"
        analyzer.export_transactions_csv(str(csv_output))
        if verbose:
            print(f"   📄 Transactions saved to: {csv_output}")
    except Exception as e:
        if verbose:
            print(f"   ⚠️  Could not save CSV: {e}")
    
    # Print summary
    if verbose:
        analyzer.print_summary()
        print(f"\n✅ Analysis saved to: {json_output}")
    
    return analysis


def main():
    """Main entry point with CLI argument parsing."""
    parser = argparse.ArgumentParser(
        description='Finance Planning Agent - Analyze bank statements using AI',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py                        # Process statements from default location
  python main.py --path ./my_statements # Process from custom path
  python main.py --no-validate          # Skip validation checks
  python main.py --quiet                # Minimal output
        """
    )
    
    parser.add_argument(
        '--path', '-p',
        type=str,
        default=None,
        help='Path to directory containing bank statement folders'
    )
    
    parser.add_argument(
        '--output', '-o',
        type=str,
        default='outputs',
        help='Output directory for analysis files (default: outputs)'
    )
    
    parser.add_argument(
        '--no-validate',
        action='store_true',
        help='Skip statement validation'
    )
    
    parser.add_argument(
        '--quiet', '-q',
        action='store_true',
        help='Minimal output (only errors and final summary)'
    )
    
    args = parser.parse_args()
    
    # Find statements directory
    try:
        if args.path:
            statements_path = args.path
            if not Path(statements_path).exists():
                print(f"❌ Specified path does not exist: {statements_path}")
                sys.exit(1)
        else:
            statements_path = find_statements_directory()
    except FileNotFoundError as e:
        print(f"❌ {e}")
        sys.exit(1)
    
    # Process statements
    analysis = process_statements(
        statements_path=statements_path,
        output_dir=args.output,
        validate=not args.no_validate,
        verbose=not args.quiet
    )
    
    # Exit with appropriate code
    if 'error' in analysis:
        sys.exit(1)
    
    sys.exit(0)


if __name__ == "__main__":
    main()

