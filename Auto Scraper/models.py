from typing import Optional, List, Dict, Any, Union
from pydantic import BaseModel, HttpUrl, Field

class GenericItem(BaseModel):
    """A general-purpose, resilient schema."""
    title: Optional[str] = Field(None, description="Name/title of the item, article, or page section.")
    description: Optional[str] = Field(None, description="Short summary in 1-3 sentences.")
    price: Optional[str] = Field(None, description="Price string if present, keep currency as-is.")
    rating: Optional[str] = Field(None, description="Rating value text (e.g., '4.5/5' or '4.5').")
    reviews: Optional[str] = Field(None, description="Count or text describing reviews.")
    url: Optional[str] = Field(None, description="Source URL of the item.")

class Venue(BaseModel):
    """Schema for venue/location information."""
    name: Optional[str] = Field(None, description="Venue name")
    location: Optional[str] = Field(None, description="Venue location/address")
    price: Optional[str] = Field(None, description="Price information")
    capacity: Optional[str] = Field(None, description="Venue capacity")
    rating: Optional[str] = Field(None, description="Venue rating")
    reviews: Optional[str] = Field(None, description="Review information")
    description: Optional[str] = Field(None, description="One sentence venue description.")
    url: Optional[str] = Field(None, description="Venue URL")

class Article(BaseModel):
    """Schema for news articles or blog posts."""
    headline: Optional[str] = Field(None, description="Article headline/title")
    author: Optional[str] = Field(None, description="Article author")
    published_date: Optional[str] = Field(None, description="Publication date")
    summary: Optional[str] = Field(None, description="Article summary")
    url: Optional[str] = Field(None, description="Article URL")

class Product(BaseModel):
    """Basic product schema."""
    name: Optional[str] = Field(None, description="Product name")
    brand: Optional[str] = Field(None, description="Product brand")
    price: Optional[str] = Field(None, description="Product price")
    availability: Optional[str] = Field(None, description="Stock availability")
    rating: Optional[str] = Field(None, description="Product rating")
    reviews: Optional[str] = Field(None, description="Review information")
    description: Optional[str] = Field(None, description="Product description")
    url: Optional[str] = Field(None, description="Product URL")

class EnhancedProduct(BaseModel):
    """Enhanced product model matching the specified JSON schema."""
    product_name: Optional[str] = Field(
        None, 
        description="Full product name including brand and model number"
    )
    product_price: Optional[str] = Field(
        None, 
        description="Product price with currency symbol (e.g., '$29.99')"
    )
    product_description: Optional[str] = Field(
        None, 
        description="Detailed product description including features and benefits"
    )
    brand: Optional[str] = Field(
        None, 
        description="Brand or manufacturer name"
    )
    part_number: Optional[str] = Field(
        None, 
        description="Product part number, SKU, or model number"
    )
    availability: Optional[str] = Field(
        None, 
        description="Stock status or availability information (e.g., 'In Stock', 'Out of Stock')"
    )
    images: Optional[List[str]] = Field(
        default_factory=list, 
        description="List of product image URLs"
    )
    specifications: Optional[Dict[str, Union[str, int, float, bool]]] = Field(
        default_factory=dict, 
        description="Product specifications as key-value pairs"
    )
    rating: Optional[str] = Field(
        None,
        description="Product rating (e.g., '4.5/5', '4.5 stars')"
    )
    review_count: Optional[str] = Field(
        None,
        description="Number of reviews (e.g., '150 reviews', '1.2k')"
    )
    category: Optional[str] = Field(
        None,
        description="Product category or type"
    )
    features: Optional[List[str]] = Field(
        default_factory=list,
        description="List of key product features"
    )
    dimensions: Optional[str] = Field(
        None,
        description="Product dimensions if available"
    )
    weight: Optional[str] = Field(
        None,
        description="Product weight if available"
    )
    warranty: Optional[str] = Field(
        None,
        description="Warranty information if available"
    )

# Schema registry
SCHEMAS = {
    "generic": GenericItem,
    "venue": Venue,
    "article": Article,
    "product": Product,
    "enhanced_product": EnhancedProduct,
}

# JSON schema for validation (enhanced product)
ENHANCED_PRODUCT_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "product_name": {
            "type": ["string", "null"],
            "description": "Full product name including brand and model number"
        },
        "product_price": {
            "type": ["string", "null"],
            "description": "Product price with currency symbol"
        },
        "product_description": {
            "type": ["string", "null"],
            "description": "Detailed product description including features"
        },
        "brand": {
            "type": ["string", "null"],
            "description": "Brand or manufacturer name"
        },
        "part_number": {
            "type": ["string", "null"],
            "description": "Product part number, SKU, or model number"
        },
        "availability": {
            "type": ["string", "null"],
            "description": "Stock status or availability information"
        },
        "images": {
            "type": "array",
            "items": {"type": "string"},
            "description": "List of product image URLs"
        },
        "specifications": {
            "type": "object",
            "additionalProperties": {"type": ["string", "number", "boolean"]},
            "description": "Product specifications as key-value pairs"
        },
        "rating": {
            "type": ["string", "null"],
            "description": "Product rating"
        },
        "review_count": {
            "type": ["string", "null"],
            "description": "Number of reviews"
        },
        "category": {
            "type": ["string", "null"],
            "description": "Product category or type"
        },
        "features": {
            "type": "array",
            "items": {"type": "string"},
            "description": "List of key product features"
        },
        "dimensions": {
            "type": ["string", "null"],
            "description": "Product dimensions"
        },
        "weight": {
            "type": ["string", "null"],
            "description": "Product weight"
        },
        "warranty": {
            "type": ["string", "null"],
            "description": "Warranty information"
        }
    }
}

# Generic JSON schema that works for all models
def get_schema_for_model(model_name: str) -> dict:
    """Get JSON schema for a specific model."""
    if model_name in SCHEMAS:
        return SCHEMAS[model_name].model_json_schema()
    else:
        raise ValueError(f"Unknown schema: {model_name}. Available: {list(SCHEMAS.keys())}")

# Validation functions
def validate_extracted_data(data: dict, schema_name: str) -> bool:
    """Validate extracted data against a schema."""
    try:
        schema_model = SCHEMAS[schema_name]
        schema_model.model_validate(data)
        return True
    except Exception as e:
        print(f"Validation error: {e}")
        return False