from .c_ast import FileAST

class CParser:
    def parse(self, text: str) -> FileAST: ...
