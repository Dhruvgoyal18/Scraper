from unstructured.partition.pdf import partition_pdf

# from unstructured.partition.pdf import partition_pdf

# Extract elements with image support
elements = partition_pdf(
    "document.pdf", 
    strategy="hi_res",  # Uses CV + OCR for tables
    extract_image_block_types=["Image", "Table"]
)
