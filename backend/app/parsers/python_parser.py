from typing import List, Dict, Any, Optional
from tree_sitter import Language, Parser
import tree_sitter_python as tspython

from app.parsers.base import BaseParser, ASTChunk

class PythonParser(BaseParser):
    """
    AST Parser implementation for Python using tree-sitter.
    """

    def __init__(self) -> None:
        """
        Initializes the tree-sitter parser with the tree-sitter-python language.
        """
        # Using the latest tree-sitter API: Language(module.language())
        self.language = Language(tspython.language())
        self.parser = Parser(self.language)

    def parse_file(self, file_path: str, file_content: str) -> List[Dict[str, Any]]:
        """
        Parses a Python file and extracts function definitions, class definitions,
        and import statements as AST chunks.

        Args:
            file_path: The filesystem path of the file to parse.
            file_content: The textual content of the Python file.

        Returns:
            A list of dictionaries, where each dictionary represents an AST chunk
            containing the type ("function", "class", "import"), the extracted
            string content, and the line numbers.
        """
        # Handle empty or whitespace-only files gracefully
        if not file_content.strip():
            return []

        # Parse source content (expects bytes)
        source_bytes = file_content.encode("utf-8")
        tree = self.parser.parse(source_bytes)

        # Initialize the tree cursor
        cursor = tree.walk()
        chunks: List[ASTChunk] = []
        has_more = True

        # Perform an iterative pre-order AST traversal to scale to large files
        while has_more:
            node = cursor.node

            # Identify node type and map to chunk type
            chunk_type: Optional[str] = None
            if node.type == "function_definition":
                chunk_type = "function"
            elif node.type == "class_definition":
                chunk_type = "class"
            elif node.type in ("import_statement", "import_from_statement"):
                chunk_type = "import"

            if chunk_type is not None:
                # Extract text content
                content = node.text.decode("utf-8")

                # Extract start and end lines (convert 0-indexed to 1-indexed)
                start_line = node.start_point.row + 1
                end_line = node.end_point.row + 1

                # Extract name for function/class definitions
                name: Optional[str] = None
                if chunk_type in ("function", "class"):
                    name_node = node.child_by_field_name("name")
                    if name_node is not None:
                        name = name_node.text.decode("utf-8")

                # Create and validate the chunk using our Pydantic model
                chunk = ASTChunk(
                    type=chunk_type,
                    content=content,
                    start_line=start_line,
                    end_line=end_line,
                    name=name
                )
                chunks.append(chunk)

            # Move cursor to the next node in pre-order traversal
            # 1. Try to go to the first child
            if cursor.goto_first_child():
                continue

            # 2. Try to go to the next sibling
            if cursor.goto_next_sibling():
                continue

            # 3. If no sibling, move back up to parent and try next sibling of parent
            ret = True
            while ret:
                if not cursor.goto_parent():
                    has_more = False
                    break
                if cursor.goto_next_sibling():
                    break

        # Return structured list of dictionaries
        return [chunk.model_dump() for chunk in chunks]
