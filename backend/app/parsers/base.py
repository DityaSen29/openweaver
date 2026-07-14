from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field

class ASTChunk(BaseModel):
    """
    Pydantic model representing a structured AST chunk extracted from a source file.
    """
    type: str = Field(
        ...,
        description="The type of the AST node, e.g., 'function', 'class', 'import'"
    )
    content: str = Field(
        ...,
        description="The raw string content of the extracted code block"
    )
    start_line: int = Field(
        ...,
        description="The 1-indexed start line number of the code block"
    )
    end_line: int = Field(
        ...,
        description="The 1-indexed end line number of the code block"
    )
    name: Optional[str] = Field(
        None,
        description="The name identifier of the class or function, if applicable"
    )

class BaseParser(ABC):
    """
    Abstract base class for all language-specific AST parsers in the OpenWeaver platform.
    """

    @abstractmethod
    def parse_file(self, file_path: str, file_content: str) -> List[Dict[str, Any]]:
        """
        Parses the content of a file and extracts a list of AST chunks.

        Args:
            file_path: The filesystem path (or relative path) of the file to parse.
            file_content: The textual content of the file.

        Returns:
            A list of dictionaries, where each dictionary matches the ASTChunk schema.
        """
        pass
