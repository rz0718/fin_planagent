"""
Statement Processor - Converts PDFs and CSVs to base64 for LLM processing

This module handles file discovery and encoding for bank statements.
It does NOT extract text from PDFs - that is handled directly by the LLM.
"""
import base64
from pathlib import Path
from typing import Dict, List, Optional


class StatementProcessor:
    """
    Processes bank statement files for LLM analysis.
    
    Supports:
    - PDF files (sent directly to LLM as base64)
    - CSV files (read and encoded as text)
    """
    
    SUPPORTED_EXTENSIONS = {'.pdf', '.csv'}
    
    @staticmethod
    def encode_pdf_to_base64(file_path: str) -> str:
        """
        Read PDF file and encode to base64 string.
        
        Args:
            file_path: Path to the PDF file
            
        Returns:
            Base64 encoded string of the PDF content
            
        Raises:
            FileNotFoundError: If file doesn't exist
            IOError: If file cannot be read
        """
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
        
        if path.suffix.lower() != '.pdf':
            raise ValueError(f"Expected PDF file, got: {path.suffix}")
        
        with open(file_path, 'rb') as pdf_file:
            pdf_bytes = pdf_file.read()
            base64_encoded = base64.b64encode(pdf_bytes).decode('utf-8')
        
        return base64_encoded
    
    @staticmethod
    def encode_csv_to_base64(file_path: str) -> str:
        """
        Read CSV file and encode to base64 string.
        
        Args:
            file_path: Path to the CSV file
            
        Returns:
            Base64 encoded string of the CSV content
        """
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
        
        with open(file_path, 'r', encoding='utf-8') as csv_file:
            csv_content = csv_file.read()
            base64_encoded = base64.b64encode(csv_content.encode('utf-8')).decode('utf-8')
        
        return base64_encoded
    
    @staticmethod
    def get_file_type(file_path: str) -> str:
        """
        Determine the type of a statement file.
        
        Args:
            file_path: Path to the file
            
        Returns:
            File type string: 'pdf' or 'csv'
        """
        return Path(file_path).suffix.lower().lstrip('.')
    
    def get_bank_statements(
        self, 
        base_path: str = "bank_statements",
        include_subdirs: bool = True
    ) -> Dict[str, List[str]]:
        """
        Scan directory and return dict of {bank_name: [file_paths]}.
        
        Supports PDF and CSV files. Organizes files by bank name based on
        directory structure (assumes bank_statements/BankName/files.pdf structure).
        
        Args:
            base_path: Root directory containing bank statement folders
            include_subdirs: Whether to search subdirectories
            
        Returns:
            Dictionary mapping bank names to lists of file paths
            
        Example:
            >>> processor = StatementProcessor()
            >>> statements = processor.get_bank_statements("bank_statements")
            >>> print(statements)
            {'Chase': ['/path/to/chase_jan.pdf'], 'BofA': ['/path/to/bofa_jan.pdf']}
        """
        base = Path(base_path)
        
        if not base.exists():
            print(f"⚠️  Directory not found: {base_path}")
            return {}
        
        bank_statements: Dict[str, List[str]] = {}
        
        # Method 1: Look for bank name directories (bank_statements/BankName/*.pdf)
        for item in base.iterdir():
            if item.is_dir():
                bank_name = item.name
                statements = []
                
                # Search for statement files in this bank's directory
                pattern = "**/*" if include_subdirs else "*"
                for file_path in item.glob(pattern):
                    if file_path.is_file() and file_path.suffix.lower() in self.SUPPORTED_EXTENSIONS:
                        statements.append(str(file_path.absolute()))
                
                if statements:
                    bank_statements[bank_name] = sorted(statements)
        
        # Method 2: If no subdirectories found, look for files directly
        if not bank_statements:
            direct_files = []
            for file_path in base.glob("*"):
                if file_path.is_file() and file_path.suffix.lower() in self.SUPPORTED_EXTENSIONS:
                    direct_files.append(str(file_path.absolute()))
            
            if direct_files:
                # Try to infer bank name from filename or use "Unknown"
                for file_path in direct_files:
                    bank_name = self._infer_bank_name(file_path)
                    if bank_name not in bank_statements:
                        bank_statements[bank_name] = []
                    bank_statements[bank_name].append(file_path)
        
        return bank_statements
    
    def _infer_bank_name(self, file_path: str) -> str:
        """
        Try to infer bank name from filename.
        
        Args:
            file_path: Path to the statement file
            
        Returns:
            Inferred bank name or 'Unknown Bank'
        """
        filename = Path(file_path).stem.lower()
        
        # Common bank name patterns
        known_banks = [
            'chase', 'bofa', 'bank of america', 'wells fargo', 'wellsfargo',
            'citi', 'citibank', 'capital one', 'capitalone', 'amex',
            'american express', 'discover', 'usaa', 'pnc', 'td bank',
            'dbs', 'uob', 'ocbc', 'hsbc', 'standard chartered', 'maybank',
            'posb', 'citibank'
        ]
        
        for bank in known_banks:
            if bank.replace(' ', '') in filename.replace(' ', ''):
                return bank.title()
        
        return 'Unknown Bank'
    
    def encode_file(self, file_path: str) -> tuple[str, str]:
        """
        Encode any supported file to base64.
        
        Args:
            file_path: Path to the file
            
        Returns:
            Tuple of (base64_content, media_type)
        """
        file_type = self.get_file_type(file_path)
        
        if file_type == 'pdf':
            return self.encode_pdf_to_base64(file_path), 'application/pdf'
        elif file_type == 'csv':
            return self.encode_csv_to_base64(file_path), 'text/csv'
        else:
            raise ValueError(f"Unsupported file type: {file_type}")
    
    def get_file_info(self, file_path: str) -> Dict:
        """
        Get metadata about a statement file.
        
        Args:
            file_path: Path to the file
            
        Returns:
            Dictionary with file metadata
        """
        path = Path(file_path)
        
        return {
            'path': str(path.absolute()),
            'name': path.name,
            'type': self.get_file_type(file_path),
            'size_bytes': path.stat().st_size,
            'size_mb': round(path.stat().st_size / (1024 * 1024), 2)
        }


def main():
    """Test the StatementProcessor"""
    processor = StatementProcessor()
    
    # Test scanning for statements
    print("Scanning for bank statements...")
    
    # Try multiple possible paths
    possible_paths = ['statements/banks', 'statements']
    
    for path in possible_paths:
        statements = processor.get_bank_statements(path)
        if statements:
            print(f"\n✅ Found statements in: {path}")
            for bank, files in statements.items():
                print(f"\n🏦 {bank}:")
                for f in files:
                    info = processor.get_file_info(f)
                    print(f"   📄 {info['name']} ({info['size_mb']} MB)")
            break
    else:
        print("❌ No statements found in any known location")


if __name__ == "__main__":
    main()

