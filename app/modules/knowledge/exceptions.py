class KnowledgeError(Exception):
    """Base exception for knowledge module."""


class KnowledgeBaseNotFoundError(KnowledgeError):
    pass


class KnowledgeBaseAlreadyExistsError(KnowledgeError):
    pass


class DocumentNotFoundError(KnowledgeError):
    pass


class DuplicateDocumentError(KnowledgeError):
    pass


class InvalidFileTypeError(KnowledgeError):
    pass


class FileTooLargeError(KnowledgeError):
    pass


class EmptyFileError(KnowledgeError):
    pass
