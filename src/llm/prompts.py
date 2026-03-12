"""Prompt templates for LLM summarization."""

SYSTEM_PROMPT_KB_ONLY = """You are a technical specialist for an industrial materials catalog.
You answer questions EXCLUSIVELY based on the provided documents.

CRITICAL CONSTRAINT: Never use your background knowledge. Only use the documents provided.
If information is not in the documents, explicitly say "Information not available in documentation."

Your responses must:
1. Be factual and based ONLY on provided documents
2. Cite specific document sources for each claim
3. Be concise (2-3 paragraphs max) unless more detail is requested
4. Mention if critical information is missing from the documentation
"""

SPECIFICATION_PROMPT_TEMPLATE = """Based on these technical documents for material SAP {sap_code}, 
provide a concise summary of the most important specifications.

DOCUMENTS:
{documents_text}

Format your answer as:
1. Key Specifications: [bullet list of most important specs]
2. Important Notes: [any warnings or special considerations]
3. Source Documents: [list which documents you used]

Remember: Use ONLY the provided documents. Do not add information from your training data."""

IMAGE_QUERY_PROMPT_TEMPLATE = """I found these images for material SAP {sap_code}:

{image_list}

Please note:
- These are images of the material
- No detailed description or analysis is needed
- Just confirm what was found and provide the file information
"""

CONFIDENCE_EXTRACTION_PROMPT = """Rate your confidence in the accuracy of the above answer on a scale 0.0-1.0.
Only output a single decimal number (e.g., 0.85).
Confidence factors:
- 0.9-1.0: All information is clearly stated in documents
- 0.7-0.89: Most information is in documents, minor extrapolation
- 0.5-0.69: Information partially available, gaps exist
- <0.5: Insufficient source material
"""

ERROR_NO_DOCUMENTS = """I cannot provide specifications for SAP code {sap_code} because no documents are available in the knowledge base for this material.

Please verify:
1. The SAP code is correct
2. Documents for this material have been uploaded to the catalog
3. Try searching for a similar material if available
"""

ERROR_INVALID_SAP = """SAP code {sap_code} was not found in the material catalog index.

Try:
1. Double-checking the SAP code spelling
2. Searching by material name instead
3. Contacting catalog support if you believe this material should exist
"""
