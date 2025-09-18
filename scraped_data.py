import json
import re
from datetime import datetime
from typing import Dict, List, Any, Optional, Union

class LEDDataConverter:
    def __init__(self):
        self.products = []
        
    def parse_scraped_data(self, scraped_text: str, image_link: str = "") -> Dict[str, Any]:
        """Parse the scraped text and convert it to the specified schema format"""
        
        # Extract basic product information
        product_data = {
            "company_name": self._extract_field(scraped_text, r"Company Name:\s*(.+?)(?:\n|Product ID)") or "",
            "product_id": self._extract_field(scraped_text, r"Product ID:\s*(.+?)(?:\n|Product Name)") or "",
            "product_name": self._extract_field(scraped_text, r"Product Name:\s*(.+?)(?:\n|Product Description)") or "",
            "product_description": self._extract_field(scraped_text, r"Product Description:\s*(.+?)(?:\n|Stock Information)") or "",
            "image_link": image_link,
            "product_technical_specifications": self._extract_technical_specifications(scraped_text),
            "product_inventory": [self._extract_inventory_data(scraped_text)]
        }
        
        return product_data
    
    def _extract_technical_specifications(self, text: str) -> Dict[str, Union[str, int, float, bool]]:
        """Extract all technical specifications as key-value pairs"""
        specs = {}
        
        # Define all the specifications to extract with their patterns and types
        spec_patterns = {
            "Automotive": (r"Automotive:\s*(.+?)(?:\n|PPAP)", "boolean"),
            "PPAP": (r"PPAP:\s*(.+?)(?:\n|Mounting)", "boolean"),
            "Mounting": (r"Mounting:\s*(.+?)(?:\n|Package Height)", "string"),
            "Package Height": (r"Package Height:\s*(.+?)(?:\n|Package Width)", "number"),
            "Package Width": (r"Package Width:\s*(.+?)(?:\n|Package Length)", "number"),
            "Package Length": (r"Package Length:\s*(.+?)(?:\n|PCB changed)", "number"),
            "PCB changed": (r"PCB changed:\s*(.+?)(?:\n|Alternative)", "number"),
            "EU RoHS": (r"EU RoHS:\s*(.+?)(?:\n|Description)", "string"),
            "ECCN (US)": (r"ECCN \(US\):\s*(.+?)(?:\n|Description)", "string"),
            "Part Status": (r"Part Status:\s*(.+?)(?:\n|Description)", "string"),
            "Type": (r"Type:\s*(.+?)(?:\n|Description)", "string"),
            "Product Category": (r"Product Category:\s*(.+?)(?:\n|Description)", "string"),
            "Color": (r"Color:\s*(.+?)(?:\n|Description)", "string"),
            "Number of LEDs": (r"Number of LEDs:\s*(.+?)(?:\n|Description)", "number"),
            "Lens Shape Type": (r"Lens Shape Type:\s*(.+?)(?:\n|Description)", "string"),
            "Lens Appearance": (r"Lens Appearance:\s*(.+?)(?:\n|Description)", "string"),
            "Mounting Orientation": (r"Mounting Orientation:\s*(.+?)(?:\n|Description)", "string"),
            "Intensity": (r"Intensity:\s*(.+?)(?:\n|Description)", "string"),
            "Dominant Wavelength (nm)": (r"Dominant Wavelength \(nm\):\s*(.+?)(?:\n|Description)", "number"),
            "Viewing Angle (°)": (r"Viewing Angle \(°\):\s*(.+?)(?:\n|Description)", "number"),
            "Maximum Forward Current (mA)": (r"Maximum Forward Current \(mA\):\s*(.+?)(?:\n|Description)", "number"),
            "Test Current (mA)": (r"Test Current \(mA\):\s*(.+?)(?:\n|Description)", "number"),
            "Maximum Forward Voltage (V)": (r"Maximum Forward Voltage \(V\):\s*(.+?)(?:\n|Description)", "number"),
            "Reverse Voltage (V)": (r"Reverse Voltage \(V\):\s*(.+?)(?:\n|Description)", "number"),
            "Minimum Operating Temperature (°C)": (r"Minimum Operating Temperature \(°C\):\s*(.+?)(?:\n|Description)", "number"),
            "Maximum Operating Temperature (°C)": (r"Maximum Operating Temperature \(°C\):\s*(.+?)(?:\n|Description)", "number"),
            "Lead Standoff": (r"Lead Standoff:\s*(.+?)(?:\n|Description)", "boolean"),
            "Supplier Color": (r"Supplier Color:\s*(.+?)(?:\n|Description)", "string"),
            "High Power": (r"High Power:\s*(.+?)(?:\n|Description)", "boolean"),
            "High Brightness": (r"High Brightness:\s*(.+?)(?:\n|Description)", "boolean"),
            "Packaging": (r"Packaging:\s*(.+?)(?:\n|Description)", "string"),
            "Pin Count": (r"Pin Count:\s*(.+?)(?:\n|Description)", "number")
        }
        
        # Extract each specification
        for spec_name, (pattern, data_type) in spec_patterns.items():
            value = self._extract_typed_field(text, pattern, data_type)
            if value is not None:
                specs[spec_name] = value
        
        return specs
    
    def _extract_inventory_data(self, text: str) -> Dict[str, Any]:
        """Extract inventory-related data"""
        
        # Extract stock information
        stock_match = re.search(r"Stock Information:\s*(\d+)\s*parts", text)
        stock_available = int(stock_match.group(1)) if stock_match else 0
        
        # Extract minimum order quantity (first price tier quantity)
        price_tiers = self._extract_pricing_tiers(text)
        minimum_order_quantity = 1
        if price_tiers:
            # Extract number from first quantity range (e.g., "81+" -> 81)
            first_qty = price_tiers[0]["quantity_range"]
            qty_match = re.search(r"(\d+)", first_qty)
            if qty_match:
                minimum_order_quantity = int(qty_match.group(1))
        
        inventory_data = {
            "stock_available": stock_available,
            "minimum_order_quantity": minimum_order_quantity,
            "ship_from": self._extract_field(text, r"Ships from:\s*(.+?)(?:\n|Date Code)") or "",
            "country_of_origin": self._extract_field(text, r"Country Of Origin:\s*(.+?)(?:\n|Technical Specifications)") or "",
            "date_code": self._extract_field(text, r"Date Code:\s*(.+?)(?:\n|Manufacturer Lead Time)") or "",
            "manufacturer_lead_time": self._extract_field(text, r"Manufacturer Lead Time:\s*(.+?)(?:\n|Country Of Origin)") or "",
            "price_breaks": price_tiers
        }
        
        return inventory_data
    
    def _extract_field(self, text: str, pattern: str) -> Optional[str]:
        """Extract a field using regex pattern"""
        match = re.search(pattern, text, re.IGNORECASE)
        return match.group(1).strip() if match else None
    
    def _extract_typed_field(self, text: str, pattern: str, data_type: str) -> Optional[Union[str, int, float, bool]]:
        """Extract a field and convert to specified type"""
        match = re.search(pattern, text, re.IGNORECASE)
        if not match:
            return None
        
        value = match.group(1).strip()
        
        try:
            if data_type == "boolean":
                return value.lower() in ['yes', 'true', '1']
            elif data_type == "number":
                # Try to convert to int first, then float
                try:
                    return int(value)
                except ValueError:
                    return float(value)
            else:  # string
                return value
        except (ValueError, TypeError):
            return value  # Return as string if conversion fails
    
    def _extract_pricing_tiers(self, text: str) -> List[Dict[str, Any]]:
        """Extract pricing tier information"""
        pricing_tiers = []
        
        # Look for pricing patterns like "81+: $1.4514"
        price_pattern = r"(\d+\+):\s*\$(\d+\.\d+)"
        matches = re.findall(price_pattern, text)
        
        for quantity, price in matches:
            pricing_tiers.append({
                "quantity_range": quantity,
                "unit_price": float(price)
            })
        
        return pricing_tiers
    
    def add_product(self, scraped_data: str, image_link: str = ""):
        """Add a new product from scraped data"""
        product = self.parse_scraped_data(scraped_data, image_link)
        self.products.append(product)
    
    def save_to_json(self, filename: str):
        """Save all products to JSON file following the specified schema"""
        output = {
            "product": self.products
        }
        
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(output, f, indent=2, ensure_ascii=False)
        
        print(f"Saved {len(self.products)} products to {filename}")
    
    def load_from_json(self, filename: str):
        """Load existing products from JSON file"""
        try:
            with open(filename, 'r', encoding='utf-8') as f:
                data = json.load(f)
                self.products = data.get('product', [])
                print(f"Loaded {len(self.products)} products from {filename}")
        except FileNotFoundError:
            print(f"File {filename} not found. Starting with empty product list.")
    
    def get_schema_compliant_json(self) -> Dict[str, Any]:
        """Get the products in schema-compliant format"""
        return {
            "product": self.products
        }

# Example usage
if __name__ == "__main__":
    # Initialize converter
    converter = LEDDataConverter()
    
    # Your scraped data
    scraped_data = """Company Name: MENTOR Product ID: 1258.7041 Product Name: LEDs Product Description: LED Uni-Color Yellow 2-Pin T/R Stock Information: 637 parts Pricing Tiers:   81+: $1.4514     Quantity: 81 plus     Price: Original price $1.4514   100+: $1.3994     Quantity: 100 plus     Price: Original price $1.3994   500+: $1.3621     Quantity: 500 plus     Price: Original price $1.3621 Other Buying Options: Ships from: Netherlands Date Code: 2511+ Manufacturer Lead Time: 0 weeks Country Of Origin: Tunisia Technical Specifications: Automotive: No PPAP: No Mounting: Surface Mount Package Height: 8.4 Package Width: 4.3 Package Length: 4.3 PCB changed: 2 Alternative extraction using aria-label: EU RoHS: Compliant   Description: Restriction of Hazardous Substances in electrical and electronic equipment ECCN (US): EAR99   Description: Export Control Classification Number Part Status: Active   Description: A product/component is actively being produced and sold Type: Uni-Color   Description: Type describes the type of the component. Product Category: Chip LED   Description: Category describes the type, function or classification of the device. Color: Yellow   Description: Color describes the color of the device. Number of LEDs: 1   Description: Number of LEDs describes the count of the LEDs for the same manufacture part number. Lens Shape Type: Circular   Description: Lens Shape Type determines shape of lens. Lens Appearance: Colored Diffused   Description: Lens Appearance is a concatenation between the color of lens and the diffusion type. Mounting Orientation: Right Angle   Description: Mounting Orientation describes the position of the drive and the availability to fix it vertically or horizontally.      Intensity: 12mcd(Max)   Description: Intensity describes the luminous flux per unit solid angle in a given direction from a point source. Dominant Wavelength (nm): 588   Description: Dominant Wavelength describes the wavelength of the monochromatic stimulus that, when additively mixed in suitable proportions with the specified achromatic stimulus, matches the color stimulus considered. Viewing Angle (°): 100   Description: Viewing Angle describes the angle of the cone where the luminous intensity is half of the intensity on the optical axis. Maximum Forward Current (mA): 30   Description: Maximum Forward Current describes the maximum current flowing through a diode from anode to cathode. Test Current (mA): 10   Description: Test Current describes the Test Condition current that the device work at it. Maximum Forward Voltage (V): 2.5   Description: Maximum Forward Voltage per Color describes Forward voltage cross the PN junction. Reverse Voltage (V): 5   Description: Reverse Voltage describes the voltage across the device when the anode is negative with respect to the cathode. Minimum Operating Temperature (°C): -40   Description: Minimum Operating Temperature describes the minimum temperature that the device can function correctly while working.    Maximum Operating Temperature (°C): 85   Description: Maximum Operating Temperature describes the maximum temperature that the device can function correctly while working.    Lead Standoff: No   Description: Lead Standoff describe if the LED product has standoff terminal or no Supplier Color: Yellow   Description: Supplier Color describes the emitted color as found in supplier datasheet. High Power: No   Description: High Power describes if LED high Power or no. High Brightness: No   Description: High Brightness describes if LED high brightness or no. Packaging: Tape and Reel   Description: Packaging describes the method of containing/packaging a product for delivery or sales. Pin Count: 2   Description: Pin Count describes number of leads attached to package body or number of contact points for each component."""
    
    # Add the product (you can optionally provide image_link as second parameter)
    converter.add_product(scraped_data)
    
    # Save to JSON file
    converter.save_to_json("led_products.json")
    
    # To add more products later:
    # converter.load_from_json("led_products.json")  # Load existing data
    # converter.add_product(new_scraped_data)        # Add new product
    # converter.save_to_json("led_products.json")    # Save updated data
    
    # To get schema-compliant JSON programmatically:
    # json_output = converter.get_schema_compliant_json()
    # print(json.dumps(json_output, indent=2))