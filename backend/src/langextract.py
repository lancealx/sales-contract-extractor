"""Mock langextract module for testing purposes."""
from typing import Any, Dict, List, Union

def extract(
    text: str,
    schema: Dict[str, str],
    instruction: str,
    multiple: bool = False
) -> Union[Dict[str, Any], List[Dict[str, Any]]]:
    """
    Mock extraction function that returns empty data.
    In production, this would use LangChain/LangExtract to extract structured data.
    """
    if multiple:
        return []
    return {}
