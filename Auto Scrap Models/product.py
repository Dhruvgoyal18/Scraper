import getpass
import os
import json
import re
from typing import Dict, Any, List
from langchain_huggingface import ChatHuggingFace, HuggingFaceEndpoint
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.output_parsers import JsonOutputParser
from langchain_core.prompts import PromptTemplate

class ProductInfoExtractor:
    def __init__(self):
        """Initialize the product information extractor with HuggingFace model."""
        self.llm = HuggingFaceEndpoint(
            repo_id="deepseek-ai/DeepSeek-R1-0528",
            task="text-generation",
            max_new_tokens=2048,  # Increased for comprehensive extraction
            do_sample=False,
            repetition_penalty=1.03,
            provider="auto",
            temperature=0.1,  # Low temperature for consistent structured output
        )
        
        self.chat_model = ChatHuggingFace(llm=self.llm)
        
        # Define the JSON schema
        self.json_schema = {
            "type": "object",
            "properties": {
                "product_name": {"type": "string"},
                "product_price": {"type": "string"},
                "product_description": {"type": "string"},
                "brand": {"type": "string"},
                "part_number": {"type": "string"},
                "availability": {"type": "string"},
                "images": {"type": "array", "items": {"type": "string"}},
                "specifications": {"type": "object"}
            }
        }
        
        # Create the extraction prompt template
        self.prompt_template = self._create_prompt_template()
    
    def _create_prompt_template(self) -> PromptTemplate:
        """Create a comprehensive prompt template for product information extraction."""
        
        template = """Extract structured product information from the provided text and return it as JSON.

IMPORTANT: After your analysis, provide ONLY the final JSON output without any explanations, thinking process, or additional text.

JSON Schema to follow:
{json_schema}

Extraction Guidelines:
- product_name: Extract the complete product name including brand and model (e.g., "DAYCO 15310DR")
- product_price: Extract the main selling price (e.g., "$1.43")
- product_description: Combine all product details, features, benefits into a comprehensive description
- brand: Extract the manufacturer/brand name (e.g., "DAYCO")
- part_number: Extract the primary part/model number (e.g., "15310DR")
- availability: Extract stock status or availability info (e.g., "Only 1 Remaining")
- images: Extract ALL image URLs as an array
- specifications: Extract technical details, warranty, OEM numbers, features as key-value pairs

Product Text:
{input_text}

Analyze the text above and provide the JSON output:"""

        return PromptTemplate(
            input_variables=["input_text", "json_schema"],
            template=template
        )
    
    def _preprocess_text(self, text: str) -> str:
        """Clean and preprocess the input text for better extraction."""
        # Remove excessive whitespace and clean up formatting
        text = re.sub(r'\n\s*\n', '\n\n', text)  # Normalize line breaks
        text = re.sub(r'\s+', ' ', text)  # Normalize spaces
        text = text.strip()
        return text
    
    def _extract_manual_data(self, text: str) -> Dict[str, Any]:
        """Manually extract data using regex patterns as a reliable fallback."""
        result = {
            "product_name": "",
            "product_price": "",
            "product_description": "",
            "brand": "",
            "part_number": "",
            "availability": "",
            "images": [],
            "specifications": {}
        }
        
        # Extract product name and brand
        dayco_match = re.search(r'\*\*DAYCO\*\*\s+(\w+)', text)
        if dayco_match:
            result["brand"] = "DAYCO"
            result["part_number"] = dayco_match.group(1)
            result["product_name"] = f"DAYCO {dayco_match.group(1)}"
        
        # Extract price
        price_match = re.search(r'\$(\d+\.\d+)\s+Price', text)
        if price_match:
            result["product_price"] = f"${price_match.group(1)}"
        
        # Extract availability
        availability_match = re.search(r'\(([^)]*Only \d+ Remaining[^)]*)\)', text)
        if availability_match:
            result["availability"] = availability_match.group(1)
        
        # Extract images
        result["images"] = self._extract_images_fallback(text)
        
        # Extract description from Drive Rite section
        description_parts = []
        if "Drive Rite" in text:
            # Extract the main description
            drive_rite_match = re.search(r'Drive Rite.*?provides ([^.]+\.)', text, re.DOTALL)
            if drive_rite_match:
                description_parts.append(f"The Drive Rite line provides {drive_rite_match.group(1)}")
        
        # Extract features
        features_section = re.search(r'\*\*Features & Benefits:\*\*(.*?)(?=\n\n|\!\[)', text, re.DOTALL)
        if features_section:
            features_text = features_section.group(1).strip()
            features_text = re.sub(r'\s*\*\s*', ' ', features_text)
            description_parts.append(f"Features: {features_text}")
        
        if description_parts:
            result["product_description"] = " ".join(description_parts)
        
        # Extract specifications
        specs = {}
        
        # Warranty information
        warranty_match = re.search(r'(\d+ Day Warranty)', text)
        if warranty_match:
            specs["warranty"] = warranty_match.group(1)
        
        # Regular warranty
        regular_warranty_match = re.search(r'(\d+ Months/\d+,\d+ Miles)', text)
        if regular_warranty_match:
            specs["regular_warranty"] = regular_warranty_match.group(1)
        
        # Product line
        if "Drive Rite" in text:
            specs["product_line"] = "Drive Rite"
        
        # OEM numbers
        oem_match = re.search(r'OEM / Interchange Numbers:\s*([^-]+)', text)
        if oem_match:
            oem_numbers = re.findall(r'\b[A-Z0-9]+\b', oem_match.group(1))
            specs["oem_interchange_numbers"] = oem_numbers[:10]  # Limit to first 10
        
        # Alternate inventory numbers
        alt_match = re.search(r'Alternate Inventory Numbers:\s*([^}]+)', text)
        if alt_match:
            specs["alternate_inventory_numbers"] = alt_match.group(1).strip()
        
        # Package info
        if "Sold in packs" in text:
            pack_match = re.search(r'Sold in packs of ([^|]+)', text)
            if pack_match:
                specs["package_info"] = pack_match.group(1).strip()
        
        # Belt type and features
        if "v-ribbed belt" in text:
            specs["belt_type"] = "v-ribbed belt"
        
        if "polyester cords" in text:
            specs["construction"] = "specially treated polyester cords"
        
        if "high temperature polymer" in text:
            specs["material"] = "specialized rubber compound with high temperature polymer"
        
        result["specifications"] = specs
        
        return result
    
    def _extract_images_fallback(self, text: str) -> List[str]:
        """Extract image URLs using regex patterns."""
        image_patterns = [
            r'https?://[^\s\)\]]+\.(?:jpg|jpeg|png|gif|webp)',
            r'src="([^"]+\.(?:jpg|jpeg|png|gif|webp))"',
            r'!\[.*?\]\((https?://[^\)]+\.(?:jpg|jpeg|png|gif|webp))\)',
        ]
        
        images = []
        for pattern in image_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            images.extend(matches)
        
        return list(set(images))  # Remove duplicates
    
    def _clean_response_for_json(self, response: str) -> str:
        """Clean the DeepSeek model response to extract just the JSON part."""
        # Remove thinking tags and content
        response = re.sub(r'<think>.*?</think>', '', response, flags=re.DOTALL)
        
        # Remove any text before the first {
        json_start = response.find('{')
        if json_start != -1:
            response = response[json_start:]
        
        # Remove any text after the last }
        json_end = response.rfind('}')
        if json_end != -1:
            response = response[:json_end + 1]
        
        return response.strip()
    
    def _parse_json_response(self, response: str) -> Dict[str, Any]:
        """Parse and validate the JSON response from the model."""
        try:
            # Clean the response to extract JSON
            cleaned_response = self._clean_response_for_json(response)
            
            if cleaned_response:
                parsed_json = json.loads(cleaned_response)
                
                # Validate that required fields exist
                required_fields = ["product_name", "product_price", "product_description", 
                                 "brand", "part_number", "availability", "images", "specifications"]
                
                for field in required_fields:
                    if field not in parsed_json:
                        parsed_json[field] = "" if field != "images" and field != "specifications" else ([] if field == "images" else {})
                
                return parsed_json
            else:
                raise ValueError("No valid JSON found in response")
                
        except (json.JSONDecodeError, ValueError) as e:
            print(f"JSON parsing failed: {e}")
            print("Falling back to manual extraction...")
            return None
    
    def extract_product_info(self, input_text: str) -> Dict[str, Any]:
        """
        Extract structured product information from the input text.
        
        Args:
            input_text (str): Raw product information text
            
        Returns:
            Dict[str, Any]: Structured product information in JSON format
        """
        try:
            # Preprocess the input text
            cleaned_text = self._preprocess_text(input_text)
            
            # Create the prompt with schema and input text
            formatted_prompt = self.prompt_template.format(
                input_text=cleaned_text,
                json_schema=json.dumps(self.json_schema, indent=2)
            )
            
            # Create messages for the chat model
            messages = [
                SystemMessage(content="You are a data extraction expert. Return only valid JSON without explanations."),
                HumanMessage(content=formatted_prompt)
            ]
            
            # Get response from the model
            print("Extracting product information using AI model...")
            response = self.chat_model.invoke(messages)
            
            # Extract content from the response
            if hasattr(response, 'content'):
                response_content = response.content
            else:
                response_content = str(response)
            
            print(f"Model response received (length: {len(response_content)} chars)")
            
            # Parse the JSON response
            extracted_data = self._parse_json_response(response_content)
            
            # If AI extraction failed, use manual extraction
            if extracted_data is None:
                print("AI extraction failed. Using manual extraction...")
                extracted_data = self._extract_manual_data(input_text)
            
            # Ensure images are populated
            if not extracted_data.get("images"):
                extracted_data["images"] = self._extract_images_fallback(input_text)
            
            print("✓ Product information extracted successfully!")
            return extracted_data
            
        except Exception as e:
            print(f"Error during extraction: {e}")
            print("Falling back to manual extraction...")
            return self._extract_manual_data(input_text)
    
    def save_to_file(self, data: Dict[str, Any], filename: str = "extracted_product_info.json"):
        """Save the extracted data to a JSON file."""
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            print(f"✓ Data saved to {filename}")
        except Exception as e:
            print(f"Error saving to file: {e}")


def main():
    """Main function to demonstrate the usage."""
    
    # Sample input text (replace with your actual input)
    input_text = """
            ## [Subscribe Today & Save 10% on Your Next Order ](https://www.arrow.com/en/products/ada4412-3arqz-r7/analog-devices) ## [Subscribe Today & Save 10% on Your Next Order ](https://www.arrow.com/en/products/ada4412-3arqz-r7/analog-devices)   
  * Businesses
    * [Electronic Components](https://www.arrow.com/en/components)
    * [Enterprise Computing Solutions](https://www.arrow.com/globalecs/)        
    * [Intelligent Solutions](https://www.arrow.com/ais/)
  * About
    * [Careers](https://careers.arrow.com%20)
    * [Company](https://www.arrow.com/company)
    * [Investor Relations](http://investor.arrow.com/phoenix.zhtml?c=85834&p=irol-irhome)
    * [Newsroom](https://news.fiveyearsout.com/newsroom/default.aspx)


  * [ Login ](https://www.arrow.com/en/login?gotoSplash=true&url=http%3A%2F%2Fwww.arrow.com%2Fen%2Fproducts%2Fada4412-3arqz-r7%2Fanalog-devices "Login")        
  * [ LANGUAGE: ENG ](javascript:void\(0\); "Language")
Select your language
    * [English](https://www.arrow.com/en/products/ada4412-3arqz-r7/analog-devices)
    * [Français](https://www.arrow.com/fr-fr/products/ada4412-3arqz-r7/analog-devices)
    * [Deutsch](https://www.arrow.de/products/ada4412-3arqz-r7/analog-devices)  
    * [Italiano](https://www.arrow.com/it-it/products/ada4412-3arqz-r7/analog-devices)
    * [한국어](https://www.arrow.com/ko-kr/products/ada4412-3arqz-r7/analog-devices)
    * [Español](https://www.arrow.com/es-mx/products/ada4412-3arqz-r7/analog-devices)
    * [简体中文](https://www.arrow.com/zh-cn/products/ada4412-3arqz-r7/analog-devices)
  * [ Currency: $ USD ](javascript:void\(0\); "Currency:")
Select a currency for display
    * [ USD $ ](https://www.arrow.com/)
    * [ AUD $ ](https://www.arrow.com/)
    * [ BRL R$ ](https://www.arrow.com/)
    * [ GBP £ ](https://www.arrow.com/)
    * [ CAD $ ](https://www.arrow.com/)
    * [ CNY ¥ ](https://www.arrow.com/)
    * [ EUR € ](https://www.arrow.com/)
    * [ HKD HK$ ](https://www.arrow.com/)
    * [ INR ₹ ](https://www.arrow.com/)
    * [ JPY ¥ ](https://www.arrow.com/)
    * [ MYR RM ](https://www.arrow.com/)
    * [ MXN $ ](https://www.arrow.com/)
    * [ SGD $ ](https://www.arrow.com/)
    * [ KRW ₩ ](https://www.arrow.com/)
    * [ TWD NT$ ](https://www.arrow.com/)
  * [ MyArrow™ ](https://my.arrow.com)
  * Contact Us [](tel:1-855-326-3333)


[ Arrow Electronics Components Online ](https://www.arrow.com/en/)
All Categories
All Categories Amplifiers Attenuators Audio Components Batteries and Accessories Capacitors Circuit Protection Clock and Timing Communication Computer Products Connectors Controllers Data Acquisition Development Systems Diodes, Transistors and Thyristors Displays Drivers and Interfaces Electromechanical Switches Electronic Switches Embedded Controllers and Systems EMI/RFI Suppression Electromechanical Fasteners and Hardware Filters Kits and Tools LEDs and LED Lighting Lighting Solutions Magnetics Material Handling, Storage and Packaging Materials, Chemicals and Adhesives Mechanical Power Transmission Memory Microcontrollers and Processors Motion Control and Fluid Power Motors Multimedia Optoelectronics Crystals and Oscillators Other Pipe, Tubing, Hose and Accessories Power Management Power Supplies Process Control Programmable Devices Relays Resistors RF and Microwave Sensors Solar Standard and Specialty Logic Test and Measurement Thermal Management Tools Transceivers Wire and Cable
Search
Search  Search millions of products, datasheets, and more at Arrow Electronics  
All Categories
All Categories Amplifiers Attenuators Audio Components Batteries and Accessories Capacitors Circuit Protection Clock and Timing Communication Computer Products Connectors Controllers Data Acquisition Development Systems Diodes, Transistors and Thyristors Displays Drivers and Interfaces Electromechanical Switches Electronic Switches Embedded Controllers and Systems EMI/RFI Suppression Electromechanical Fasteners and Hardware Filters Kits and Tools LEDs and LED Lighting Lighting Solutions Magnetics Material Handling, Storage and Packaging Materials, Chemicals and Adhesives Mechanical Power Transmission Memory Microcontrollers and Processors Motion Control and Fluid Power Motors Multimedia Optoelectronics Crystals and Oscillators Other Pipe, Tubing, Hose and Accessories Power Management Power Supplies Process Control Programmable Devices Relays Resistors RF and Microwave Sensors Solar Standard and Specialty Logic Test and Measurement Thermal Management Tools Transceivers Wire and Cable
Search
Search  Search millions of products, datasheets, and more at Arrow Electronics  
  * Parametric Search


[ View cart ](https://www.arrow.com/en/cart "View cart")
Showing 0 of 0 items


  * **Total** $0.00
  * [View cart](javascript:void\(0\))


[ OpenMenuMobile ](javascript:void\(0\);)
  * [ Electronic Components ](https://www.arrow.com/en/components)
  *     * [ 1 New  ](https://www.arrow.com/en/new)
    * [ Products ](https://www.arrow.com/en/products)
    * [ Manufacturers ](https://www.arrow.com/en/manufacturers)
    * [ Datasheets ](https://www.arrow.com/en/datasheets)
    * [ Reference Designs ](https://www.arrow.com/en/reference-designs)
    * [ Verticals & Trends ](https://www.arrow.com/en/verticals-and-trends)     
    *       * [ Aerospace & Defense ](https://www.arrow.com/en/aerospace-and-defense)
      * [ Automotive/Transportation ](https://www.arrow.com/en/transportation)  
      * [ Energy Storage Systems ](https://www.arrow.com/en/energy-storage-systems)
      * [ EV Charging ](https://www.arrow.com/en/ev-charging)
      * [ Green Infrastructure ](https://www.arrow.com/en/green-infrastructure) 
      * [ Lighting ](https://www.arrow.com/en/lighting)
      * [ Medical & Healthcare ](https://www.arrow.com/en/medical)
      * [ Renewable Energy ](https://www.arrow.com/en/renewable-energy)
      * [ Robotics ](https://www.arrow.com/en/robotics)
  * [ BOM Tool ](https://www.arrow.com/en/bom-page)


*   * [ Login ](https://www.arrow.com/en/login?gotoSplash=true&url=http%3A%2F%2Fwww.arrow.com%2Fen%2Fproducts%2Fada4412-3arqz-r7%2Fanalog-devices "Login")      
  * [ MyArrow™ ](https://my.arrow.com)
  * [ LANGUAGE: ENG ](https://www.arrow.com/en/products/ada4412-3arqz-r7/analog-devices "Language")
Select your language
    * [English](https://www.arrow.com/en/products/ada4412-3arqz-r7/analog-devices)
    * [Français](https://www.arrow.com/fr-fr/products/ada4412-3arqz-r7/analog-devices)
    * [Deutsch](https://www.arrow.de/products/ada4412-3arqz-r7/analog-devices)  
    * [Italiano](https://www.arrow.com/it-it/products/ada4412-3arqz-r7/analog-devices)
    * [한국어](https://www.arrow.com/ko-kr/products/ada4412-3arqz-r7/analog-devices)
    * [Español](https://www.arrow.com/es-mx/products/ada4412-3arqz-r7/analog-devices)
    * [简体中文](https://www.arrow.com/zh-cn/products/ada4412-3arqz-r7/analog-devices)
  * [ Currency: $ USD ](https://www.arrow.com/en/products/ada4412-3arqz-r7/analog-devices "Currency:")
Select a currency for display
    * [ USD $ ](https://www.arrow.com/)
    * [ AUD $ ](https://www.arrow.com/)
    * [ BRL R$ ](https://www.arrow.com/)
    * [ GBP £ ](https://www.arrow.com/)
    * [ CAD $ ](https://www.arrow.com/)
    * [ CNY ¥ ](https://www.arrow.com/)
    * [ EUR € ](https://www.arrow.com/)
    * [ HKD HK$ ](https://www.arrow.com/)
    * [ INR ₹ ](https://www.arrow.com/)
    * [ JPY ¥ ](https://www.arrow.com/)
    * [ MYR RM ](https://www.arrow.com/)
    * [ MXN $ ](https://www.arrow.com/)
    * [ SGD $ ](https://www.arrow.com/)
    * [ KRW ₩ ](https://www.arrow.com/)
    * [ TWD NT$ ](https://www.arrow.com/)
  * Contact Us [](tel:1-855-326-3333)


* Arrow Electronics, Inc.
* Businesses
  * [Electronic Components](https://www.arrow.com/en/components)
  * [Enterprise Computing Solutions](https://www.arrow.com/globalecs/)
  * [Intelligent Solutions](https://www.arrow.com/ais/)


* About
  * [Careers](https://careers.arrow.com%20)
  * [Company](https://www.arrow.com/company)
  * [Investor Relations](http://investor.arrow.com/phoenix.zhtml?c=85834&p=irol-irhome)
  * [Newsroom](https://news.fiveyearsout.com/newsroom/default.aspx)


Search
In-Stock
Search  Search millions of products, datasheets, and more at Arrow Electronics  
Search
In-Stock
Search  Search millions of products, datasheets, and more at Arrow Electronics  
  * Parametric Search


[ Electronic Components ](https://www.arrow.com/en/components)
  * [ 1 New  ](https://www.arrow.com/en/new)
  * [ Products ](https://www.arrow.com/en/products)
  * [ Manufacturers ](https://www.arrow.com/en/manufacturers)
  * [ Datasheets ](https://www.arrow.com/en/datasheets)
  * [ Reference Designs ](https://www.arrow.com/en/reference-designs)
  * [ Verticals & Trends ](https://www.arrow.com/en/verticals-and-trends)       
    * [ Aerospace & Defense ](https://www.arrow.com/en/aerospace-and-defense)   
    * [ Automotive/Transportation ](https://www.arrow.com/en/transportation)    
    * [ Energy Storage Systems ](https://www.arrow.com/en/energy-storage-systems)
    * [ EV Charging ](https://www.arrow.com/en/ev-charging)
    * [ Green Infrastructure ](https://www.arrow.com/en/green-infrastructure)   
    * [ Lighting ](https://www.arrow.com/en/lighting)
    * [ Medical & Healthcare ](https://www.arrow.com/en/medical)
    * [ Renewable Energy ](https://www.arrow.com/en/renewable-energy)
    * [ Robotics ](https://www.arrow.com/en/robotics)
  * [ BOM Tool ](https://www.arrow.com/en/bom-page)


# Enter a **Product Category** to engage **Parametric Filters**
[](https://www.arrow.com/en/products/ada4412-3arqz-r7/analog-devices)
*= Required Field
Product Category *
[](javascript:void\(0\);)
Select a **category** to engage with parameters
Parameter
[](javascript:void\(0\);)
Parameter Value
[](javascript:void\(0\);)
[+ Additional Parameter](https://www.arrow.com/en/products/ada4412-3arqz-r7/analog-devices)
Manufacturer Manufacturer - Optional Include Manufacturer in Search
[](javascript:void\(0\);)
Part Status - _Optional_ In stock  New  Top Purchased  Top Searched
[Chat with an engineer to help you find the part you need](https://www.arrow.com/en/products/ada4412-3arqz-r7/analog-devices)
  * Recent Search


  * [ Home ](https://www.arrow.com/en/)
  * [ Categories ](https://www.arrow.com/en/categories)
  * [ Amplifiers ](https://www.arrow.com/en/categories/amplifiers)
  * [ Active Filters ](https://www.arrow.com/en/categories/amplifiers/active-filters)
  * ADA4412-3ARQZ-R7 - Analog Devices


![Analog Devices-ADA4412-3ARQZ-R7 Active Filters Active Filter Triple Low Pass 6th Order 36MHz 20-Pin QSOP T/R](https://static6.arrow.com/aropdfconversion/arrowimages/4c5cfc846612256e67182cb1904f5253014b1712/sop63p599x175-20l86_adi_n.step.jpg) [ Video Transcript ](https://www.arrow.com/en/products/ada4412-3arqz-r7/analog-devices#vt-28df728c-2a66-49f5-845d-19d61842270c)
[](https://www.arrow.com/en/products/ada4412-3arqz-r7/analog-devices)
![Active Filter Triple Low Pass 6th Order 36MHz 20-Pin QSOP T/R](https://static6.arrow.com/aropdfconversion/arrowimages/c1e4c0b5f00a757688af232879bf1e98f6f6baea/sop63p599x175-20l86_adi_n.step.jpg)
  * [Share](https://www.arrow.com/en/products/ada4412-3arqz-r7/analog-devices)  
  * [Download Pricing](https://www.arrow.com/en/products/ada4412-3arqz-r7/analog-devices)
  *

#  Analog Devices ADA4412-3ARQZ-R7 Active Filters
Active Filter Triple Low Pass 6th Order 36MHz 20-Pin QSOP T/R
[Download Datasheet](https://static6.arrow.com/aropdfconversion/e820b3db3594ebc84bdda8102441c59ddc0ae8c6/117112467ada4412_3_0.pdf)
[Symbols and Footprints](https://www.arrow.com/en/products/ada4412-3arqz-r7/analog-devices)
[ See all Active Filters by Analog Devices ](https://www.arrow.com/en/manufacturers/analog-devices/amplifiers/active-filters)
Buy Options Information

## Product Technical Specifications
EU RoHS |  **Compliant**
---|---
ECCN (US) |  **EAR99**
Part Status |  **Active**
HTS |  **8542.39.00.20**
SVHC |  **Yes**
Automotive |  **No**
PPAP |  **No**
Type |  **Low Pass Filter**
Maximum Order |  **6th**
Number of Circuits |  **3**
Cut-Off Frequency Range |  ** >=6MHz **
Cut-Off Frequency |  **36MHz**
Minimum Single Supply Voltage (V) |  **4.5**
Maximum Single Supply Voltage (V) |  **12**
Typical Single Supply Voltage (V) |  **5**
Minimum Dual Supply Voltage (V) |  **±2.25**
Maximum Dual Supply Voltage (V) |  **±6**
Typical Dual Supply Voltage (V) |  **±5**
Power Supply Type |  **Single|Dual**
Minimum Operating Temperature (°C) |  **-40**
Maximum Operating Temperature (°C) |  **85**
Packaging |  **Tape and Reel**
Mounting |  **Surface Mount**
Package Height |  **1.65(Max) mm**
Package Width |  **3.91 mm**
Package Length |  **8.66 mm**
PCB changed |  **20**
Standard Package Name |  **SO**
Supplier Package |  **QSOP**
Pin Count |  **20**
Lead Shape |  **Gull-wing**
Say goodbye to signals fading out by implementing this ADA4412-3ARQZ-R7 OP amp circuits manufactured from Analog Devices. Have a weak signal? Adopt this ADA4412-3ARQZ-R7 preamplifier from Analog Devices in your design. This part has a minimum operating temperature of -40 °C and a maximum of 85 °C. This product will be shipped in tape and reel packaging for quick mounting and safe delivery.        
## Symbols and Footprints
EDA / CAD Models |
  * **[ADA4412-3ARQZ-R7 by Ultra Librarian](https://www.arrow.com/en/products/ada4412-3arqz-r7/analog-devices) **
  * [ ![Request Free CAD Models](https://arrow.componentsearchengine.com/icon.php?mna=Analog%20Devices&mpn=ADA4412-3ARQZ-R7&lbl=1&lbc=000000&lang=en&q3=1) ](javascript:loadPartDiv\('Analog%20Devices','ADA4412-3ARQZ-R7','arrow','1','zip','0','','en','1',''\))


---|---
##  2,133 parts: Ships tomorrow
Quantity  Increments of 1  Minimum 1
Buy
Total $1.35 Price for 1
  * [Add to BOM](https://www.arrow.com/en/products/ada4412-3arqz-r7/analog-devices)


  * Service Fee : $7.00
###  Arrow Reel

**Ships from:**
    United States of America

**Date Code:**
    1616+

**Manufacturer Lead Time:**
    10 weeks

**Minimum Of :**
    1

**Maximum Of:**
    2133

**Country Of Origin:**
    Malaysia
    * Price: **$1.347**
    1. Spliced leader/trailer tape per EIA standards Leader tape:400mm=15.75", Trail tape:160mm=6.3" Custom reels are non-refundable [more information ](https://www.arrow.com/en/components-services/breaking-tape-and-reel)
  * ###  Cut Strips

**Ships from:**
    United States of America

**Date Code:**
    1616+

**Manufacturer Lead Time:**
    10 weeks

**Country Of Origin:**
    Malaysia
    * In stock: **2,133 parts**
    * Price: **$1.347**
    1. 1+ $1.3470 10+ $1.3260 25+ $1.3050 100+ $1.2840 250+ $1.2630 500+ $1.2430 1000+ $1.2220


#  item added to cart
[](https://www.arrow.com/en/products/ada4412-3arqz-r7/analog-devices)
Items in cart: 0
Subtotal: $0.00
[View cart](https://www.arrow.com/en/cart)
[Continue shopping ](https://www.arrow.com/en/products/ada4412-3arqz-r7/analog-devices)
Thank you!
[](https://www.arrow.com/en/products/ada4412-3arqz-r7/analog-devices)
Your request has been received. If pricing and lead time are available you will receive an automatic quote via email.
OK
# Request for ADA4412-3ARQZ-R7
[](https://www.arrow.com/en/products/ada4412-3arqz-r7/analog-devices)
Please submit the following information.
Quantity*
Your quote will be emailed to:
Email*
Cancel
Submit
# The BOM Tool is available only for registered users.
[](https://www.arrow.com/en/products/ada4412-3arqz-r7/analog-devices "Close")   
Please [Login](https://www.arrow.com/login) or [Create an Account](https://www.arrow.com/register) to access the BOM tool.
## Design AI-powered medical devices
Explore system design tips, part recs and AI insights to help you build faster, safer diagnostic and therapy solutions—all in Arrow’s latest white paper.       
[GET STARTED](https://www.arrow.com/en/research-and-events/articles/medical-diagnostics-whitepaper)
![ADA4412-3ARQZ-R7](https://static6.arrow.com/aropdfconversion/arrowimages/e9bca35eb38497951251026ea6cf8c43591e0a38/sop63p599x175-20l86_adi_n.step.jpg)
ADA4412-3ARQZ-R7 Analog Devices
Buy
$1.35  Price for 1
  * [Specs](https://www.arrow.com/en/products/ada4412-3arqz-r7/analog-devices#Pdp-specifications)
  * [Related Products ](https://www.arrow.com/en/products/ada4412-3arqz-r7/analog-devices#Pdp-relatedProducts)
  * [Related Products ](https://www.arrow.com/en/products/ada4412-3arqz-r7/analog-devices#jumpToReferenceDesigns)
  * [Articles & Videos](https://www.arrow.com/en/products/ada4412-3arqz-r7/analog-devices#Pdp-articlesVideos)


Thank you!
[](https://www.arrow.com/en/products/ada4412-3arqz-r7/analog-devices)
Your request has been received. If pricing and lead time are available you will receive an automatic quote via email.
OK
# Request for ADA4412-3ARQZ-R7
[](https://www.arrow.com/en/products/ada4412-3arqz-r7/analog-devices)
Please submit the following information.
Quantity*
Your quote will be emailed to:
Email*
Cancel
Submit
## Arrow Newsletters: Subscribe Now and Save 10%
[Sign Up](https://www.arrow.com/en/campaigns/arrow-email-signup)
### Connect with Electronic Components
[ Facebook ](https://www.facebook.com/ArrowDotCom)[ LinkedIn ](https://www.linkedin.com/company/arrow-components)[ Instagram ](https://www.instagram.com/arrowcomponents/)[ YouTube ](https://www.youtube.com/channel/UCPyQ-SpXmUVEyEzC_4s4pQA) 
[Contact Us](https://www.arrow.com/en/support/contact-support/contact-arrow)    
Contact and Support
  * [Contact Arrow](https://www.arrow.com/en/support/contact-support/contact-arrow)
  * [FAQs](https://www.arrow.com/en/support/contact-support/faqs)
  * [Find an Arrow Office](https://www.arrow.com/en/support/contact-support/find-an-arrow-office)
  * [Shipping Information](https://www.arrow.com/en/support/contact-support/shipping)
  * [Tariff Support](https://www.arrow.com/en/support/tariff-support/tariff-summary)
  * [Arrow Vendor Registration](https://www.arrow.com/en/support/contact-support/arrow-vendor-registration)
  * [Return Policy](https://www.arrow.com/en/legal/terms-and-conditions-of-sale)
  * [Accessibility](https://www.arrow.com/en/legal/website-accessibility-notice)
  * [Sitemap](https://www.arrow.com/en/sitemap)


Programs and Partners
  * [ArrowSphere](https://www.arrow.com/globalecs/na/platforms/arrowsphere/)    
  * [MyArrow™](https://my.arrow.com/login)
  * [Electronic Components API](https://developers.arrow.com/api/)
  * [Verical](https://www.verical.com/)


Product Categories
  * [Amplifiers](https://www.arrow.com/en/categories/amplifiers)
  * [LEDs and LED Lighting](https://www.arrow.com/en/categories/leds-and-led-lighting)
  * [Development Kits and Tools](https://www.arrow.com/en/categories/kits-and-tools/development-kits-and-tools)
  * [Sensors](https://www.arrow.com/en/categories/sensors)
  * [Relays](https://www.arrow.com/en/categories/relays)
  * [Memory](https://www.arrow.com/en/categories/memory)
  * [Resistors](https://www.arrow.com/en/categories/resistors)
  * [Wire and Cable](https://www.arrow.com/en/categories/wire-and-cable)        
  * [All Categories](https://www.arrow.com/en/product-category-sitemap)


Manufacturers
  * [Amphenol](https://www.arrow.com/en/manufacturers/amphenol)
  * [Analog Devices](https://www.arrow.com/en/manufacturers/analog-devices)     
  * [Infineon Technologies AG](https://www.arrow.com/en/manufacturers/infineon-technologies-ag)
  * [Molex](https://www.arrow.com/en/manufacturers/molex)
  * [onsemi](https://www.arrow.com/en/manufacturers/on-semiconductor)
  * [Silicon Labs](https://www.arrow.com/en/manufacturers/silicon-labs)
  * [STMicroelectronics](https://www.arrow.com/en/manufacturers/stmicroelectronics)
  * [TE Connectivity](https://www.arrow.com/en/manufacturers/te-connectivity)   


Verticals & Trends
  * [Aerospace & Defense](https://www.arrow.com/en/aerospace-and-defense)       
  * [Automotive/Transportation](https://www.arrow.com/en/transportation)        
  * [Energy Storage Systems](https://www.arrow.com/en/energy-storage-systems)   
  * [EV Charging](https://www.arrow.com/en/ev-charging)
  * [Green Infrastructure](https://www.arrow.com/en/green-infrastructure)       
  * [Lighting](https://www.arrow.com/en/lighting)
  * [Medical & Healthcare](https://www.arrow.com/en/medical)
  * [Renewable Energy](https://www.arrow.com/en/renewable-energy)
  * [Robotics](https://www.arrow.com/en/robotics)


[ ![Arrow Five Years Out](https://static4.arrow.com/-/media/arrow/images/arrow-logo/logo-arrow-five-years-out.svg) ](https://www.arrow.com/en/)
Businesses
  * [Electronic Components](https://www.arrow.com/en/components)
  * [Enterprise Computing Solutions](https://www.arrow.com/globalecs/)
  * [Intelligent Solutions](https://www.arrow.com/ais/)


About
  * [Careers](https://careers.arrow.com%20)
  * [Company](https://www.arrow.com/company)
  * [Investor Relations](http://investor.arrow.com/phoenix.zhtml?c=85834&p=irol-irhome)
  * [Newsroom](https://news.fiveyearsout.com/newsroom/default.aspx)


Connect with Arrow
[ LinkedIn ](https://www.linkedin.com/company/arrow-electronics)[ YouTube ](https://www.youtube.com/user/ArrowFiveYearsOut)[ Facebook ](https://www.facebook.com/arrowfiveyearsout)[ Instagram ](https://www.instagram.com/arrowelectronics/) [ Weibo Social ](http://weibo.com/arrowasia) [ Wechat Social ](https://www.arrow.com/-/media/arrow/Images/icons/arrow_wechat_qr1.jpeg)
  * [ Privacy Center](https://www.arrow.com/en/privacy-center)
  * [ Terms and Conditions](https://www.arrow.com/en/legal/terms-of-use)        
  * [ Cookie Policy](https://www.arrow.com/en/legal/cookie-policy)


© 2025 Arrow Electronics, Inc. All rights reserved
### We've updated our privacy policy. Please take a moment to review these changes. By clicking I Agree to Arrow Electronics [Terms Of Use](https://www.arrow.com/en/legal/terms-of-use) and have read and understand the [Privacy Policy](https://www.arrow.com/en/legal/privacy-policy) and [Cookie Policy](https://www.arrow.com/en/legal/cookie-policy).
  * [Read More](https://www.arrow.com/en/legal/privacy-policy)
  * [Accept Terms](https://www.arrow.com/en/products/ada4412-3arqz-r7/analog-devices)


[ See Short Policy ](https://www.arrow.com/en/products/ada4412-3arqz-r7/analog-devices)
Our website places cookies on your device to improve your experience and to improve our site. Read more about the cookies we use and how to disable them [here](https://www.arrow.com/en/legal/cookie-policy). Cookies and tracking technologies may be used for marketing purposes.
By clicking “Accept”, you are consenting to placement of cookies on your device and to our use of tracking technologies. Click “Read More” below for more information and instructions on how to disable cookies and tracking technologies. While acceptance of cookies and tracking technologies is voluntary, disabling them may result in the website not working properly, and certain advertisements may be less relevant to you.
We respect your privacy. Read our privacy policy [here](https://www.arrow.com/en/legal/privacy-policy)
## [Subscribe Today & Save 10% on Your Next Order ](https://www.arrow.com/en/products/ada4412-3arqz-r7/analog-devices)## [Subscribe Today & Save 10% on Your Next Order ](https://www.arrow.com/en/products/ada4412-3arqz-r7/analog-devices)    
  * Businesses
    * [Electronic Components](https://www.arrow.com/en/components)
    * [Enterprise Computing Solutions](https://www.arrow.com/globalecs/)        
    * [Intelligent Solutions](https://www.arrow.com/ais/)
  * About
    * [Careers](https://careers.arrow.com%20)
    * [Company](https://www.arrow.com/company)
    * [Investor Relations](http://investor.arrow.com/phoenix.zhtml?c=85834&p=irol-irhome)
    * [Newsroom](https://news.fiveyearsout.com/newsroom/default.aspx)


  * [Login](https://www.arrow.com/en/login?gotoSplash=true&url=http%3A%2F%2Fwww.arrow.com%2Fen%2Fproducts%2Fada4412-3arqz-r7%2Fanalog-devices "Login")
  * [LANGUAGE:ENG](javascript:void\(0\); "Language")
Select your language
    * [English](https://www.arrow.com/en/products/ada4412-3arqz-r7/analog-devices)
    * [Français](https://www.arrow.com/fr-fr/products/ada4412-3arqz-r7/analog-devices)
    * [Deutsch](https://www.arrow.de/products/ada4412-3arqz-r7/analog-devices)  
    * [Italiano](https://www.arrow.com/it-it/products/ada4412-3arqz-r7/analog-devices)
    * [한국어](https://www.arrow.com/ko-kr/products/ada4412-3arqz-r7/analog-devices)
    * [Español](https://www.arrow.com/es-mx/products/ada4412-3arqz-r7/analog-devices)
    * [简体中文](https://www.arrow.com/zh-cn/products/ada4412-3arqz-r7/analog-devices)
  * [Currency:$USD](javascript:void\(0\); "Currency:")
Select a currency for display
    * [USD$](https://www.arrow.com/)
    * [AUD$](https://www.arrow.com/)
    * [BRLR$](https://www.arrow.com/)
    * [GBP£](https://www.arrow.com/)
    * [CAD$](https://www.arrow.com/)
    * [CNY¥](https://www.arrow.com/)
    * [EUR€](https://www.arrow.com/)
    * [HKDHK$](https://www.arrow.com/)
    * [INR₹](https://www.arrow.com/)
    * [JPY¥](https://www.arrow.com/)
    * [MYRRM](https://www.arrow.com/)
    * [MXN$](https://www.arrow.com/)
    * [SGD$](https://www.arrow.com/)
    * [KRW₩](https://www.arrow.com/)
    * [TWDNT$](https://www.arrow.com/)
  * [MyArrow™](https://my.arrow.com)
  * Contact Us[](tel:1-855-326-3333)


[ Arrow Electronics Components Online ](https://www.arrow.com/en/)
All Categories
All Categories Amplifiers Attenuators Audio Components Batteries and Accessories Capacitors Circuit Protection Clock and Timing Communication Computer Products Connectors Controllers Data Acquisition Development Systems Diodes, Transistors and Thyristors Displays Drivers and Interfaces Electromechanical Switches Electronic Switches Embedded Controllers and Systems EMI/RFI Suppression Electromechanical Fasteners and Hardware Filters Kits and Tools LEDs and LED Lighting Lighting Solutions Magnetics Material Handling, Storage and Packaging Materials, Chemicals and Adhesives Mechanical Power Transmission Memory Microcontrollers and Processors Motion Control and Fluid Power Motors Multimedia Optoelectronics Crystals and Oscillators Other Pipe, Tubing, Hose and Accessories Power Management Power Supplies Process Control Programmable Devices Relays Resistors RF and Microwave Sensors Solar Standard and Specialty Logic Test and Measurement Thermal Management Tools Transceivers Wire and Cable
Search
Search Search millions of products, datasheets, and more at Arrow Electronics   
All Categories
All Categories Amplifiers Attenuators Audio Components Batteries and Accessories Capacitors Circuit Protection Clock and Timing Communication Computer Products Connectors Controllers Data Acquisition Development Systems Diodes, Transistors and Thyristors Displays Drivers and Interfaces Electromechanical Switches Electronic Switches Embedded Controllers and Systems EMI/RFI Suppression Electromechanical Fasteners and Hardware Filters Kits and Tools LEDs and LED Lighting Lighting Solutions Magnetics Material Handling, Storage and Packaging Materials, Chemicals and Adhesives Mechanical Power Transmission Memory Microcontrollers and Processors Motion Control and Fluid Power Motors Multimedia Optoelectronics Crystals and Oscillators Other Pipe, Tubing, Hose and Accessories Power Management Power Supplies Process Control Programmable Devices Relays Resistors RF and Microwave Sensors Solar Standard and Specialty Logic Test and Measurement Thermal Management Tools Transceivers Wire and Cable
Search
Search Search millions of products, datasheets, and more at Arrow Electronics   
  * Parametric Search


[ View cart ](https://www.arrow.com/en/cart "View cart")


  * **Total**
  * [View cart](javascript:void\(0\))


[OpenMenuMobile](javascript:void\(0\);)
  * [ Electronic Components ](https://www.arrow.com/en/components)
  *     * [ 1New  ](https://www.arrow.com/en/new)
    * [Products](https://www.arrow.com/en/products)
    * [Manufacturers](https://www.arrow.com/en/manufacturers)
    * [Datasheets](https://www.arrow.com/en/datasheets)
    * [Reference Designs](https://www.arrow.com/en/reference-designs)
    * [Verticals & Trends](https://www.arrow.com/en/verticals-and-trends)       
    *       * [Aerospace & Defense](https://www.arrow.com/en/aerospace-and-defense)
      * [Automotive/Transportation](https://www.arrow.com/en/transportation)    
      * [Energy Storage Systems](https://www.arrow.com/en/energy-storage-systems)
      * [EV Charging](https://www.arrow.com/en/ev-charging)
      * [Green Infrastructure](https://www.arrow.com/en/green-infrastructure)   
      * [Lighting](https://www.arrow.com/en/lighting)
      * [Medical & Healthcare](https://www.arrow.com/en/medical)
      * [Renewable Energy](https://www.arrow.com/en/renewable-energy)
      * [Robotics](https://www.arrow.com/en/robotics)
    * [BOM Tool](https://www.arrow.com/en/bom-page)
  *     * [Login](https://www.arrow.com/en/login?gotoSplash=true&url=http%3A%2F%2Fwww.arrow.com%2Fen%2Fproducts%2Fada4412-3arqz-r7%2Fanalog-devices "Login")    
    * [MyArrow™](https://my.arrow.com)
    * [LANGUAGE:ENG](https://www.arrow.com/en/products/ada4412-3arqz-r7/analog-devices "Language")
Select your language
      * [English](https://www.arrow.com/en/products/ada4412-3arqz-r7/analog-devices)
      * [Français](https://www.arrow.com/fr-fr/products/ada4412-3arqz-r7/analog-devices)
      * [Deutsch](https://www.arrow.de/products/ada4412-3arqz-r7/analog-devices)
      * [Italiano](https://www.arrow.com/it-it/products/ada4412-3arqz-r7/analog-devices)
      * [한국어](https://www.arrow.com/ko-kr/products/ada4412-3arqz-r7/analog-devices)
      * [Español](https://www.arrow.com/es-mx/products/ada4412-3arqz-r7/analog-devices)
      * [简体中文](https://www.arrow.com/zh-cn/products/ada4412-3arqz-r7/analog-devices)
    * [Currency:$USD](https://www.arrow.com/en/products/ada4412-3arqz-r7/analog-devices "Currency:")
Select a currency for display
      * [USD$](https://www.arrow.com/)
      * [AUD$](https://www.arrow.com/)
      * [BRLR$](https://www.arrow.com/)
      * [GBP£](https://www.arrow.com/)
      * [CAD$](https://www.arrow.com/)
      * [CNY¥](https://www.arrow.com/)
      * [EUR€](https://www.arrow.com/)
      * [HKDHK$](https://www.arrow.com/)
      * [INR₹](https://www.arrow.com/)
      * [JPY¥](https://www.arrow.com/)
      * [MYRRM](https://www.arrow.com/)
      * [MXN$](https://www.arrow.com/)
      * [SGD$](https://www.arrow.com/)
      * [KRW₩](https://www.arrow.com/)
      * [TWDNT$](https://www.arrow.com/)
    * Contact Us[](tel:1-855-326-3333)
  * Arrow Electronics, Inc.
  * Businesses
    * [Electronic Components](https://www.arrow.com/en/components)
    * [Enterprise Computing Solutions](https://www.arrow.com/globalecs/)        
    * [Intelligent Solutions](https://www.arrow.com/ais/)
  * About
    * [Careers](https://careers.arrow.com%20)
    * [Company](https://www.arrow.com/company)
    * [Investor Relations](http://investor.arrow.com/phoenix.zhtml?c=85834&p=irol-irhome)
    * [Newsroom](https://news.fiveyearsout.com/newsroom/default.aspx)


Search
In-Stock
Search Search millions of products, datasheets, and more at Arrow Electronics   
Search
In-Stock
Search Search millions of products, datasheets, and more at Arrow Electronics   
  * Parametric Search


[ Electronic Components ](https://www.arrow.com/en/components)
  * [ 1New  ](https://www.arrow.com/en/new)
  * [Products](https://www.arrow.com/en/products)
  * [Manufacturers](https://www.arrow.com/en/manufacturers)
  * [Datasheets](https://www.arrow.com/en/datasheets)
  * [Reference Designs](https://www.arrow.com/en/reference-designs)
  * [Verticals & Trends](https://www.arrow.com/en/verticals-and-trends)
    * [Aerospace & Defense](https://www.arrow.com/en/aerospace-and-defense)     
    * [Automotive/Transportation](https://www.arrow.com/en/transportation)      
    * [Energy Storage Systems](https://www.arrow.com/en/energy-storage-systems) 
    * [EV Charging](https://www.arrow.com/en/ev-charging)
    * [Green Infrastructure](https://www.arrow.com/en/green-infrastructure)     
    * [Lighting](https://www.arrow.com/en/lighting)
    * [Medical & Healthcare](https://www.arrow.com/en/medical)
    * [Renewable Energy](https://www.arrow.com/en/renewable-energy)
    * [Robotics](https://www.arrow.com/en/robotics)
  * [BOM Tool](https://www.arrow.com/en/bom-page)


  * [Home](https://www.arrow.com/en/)
  * [Categories](https://www.arrow.com/en/categories)
  * [Amplifiers](https://www.arrow.com/en/categories/amplifiers)
  * [Active Filters](https://www.arrow.com/en/categories/amplifiers/active-filters)
  * ADA4412-3ARQZ-R7 - Analog Devices


![Analog Devices-ADA4412-3ARQZ-R7 Active Filters Active Filter Triple Low Pass 6th Order 36MHz 20-Pin QSOP T/R](https://static6.arrow.com/aropdfconversion/arrowimages/4c5cfc846612256e67182cb1904f5253014b1712/sop63p599x175-20l86_adi_n.step.jpg)[ Video Transcript ](https://www.arrow.com/en/products/ada4412-3arqz-r7/analog-devices#vt-28df728c-2a66-49f5-845d-19d61842270c)
[](https://www.arrow.com/en/products/ada4412-3arqz-r7/analog-devices)
![Active Filter Triple Low Pass 6th Order 36MHz 20-Pin QSOP T/R](https://static6.arrow.com/aropdfconversion/arrowimages/c1e4c0b5f00a757688af232879bf1e98f6f6baea/sop63p599x175-20l86_adi_n.step.jpg)
  * [](https://www.arrow.com/en/products/ada4412-3arqz-r7/analog-devices)       
  * [](https://www.arrow.com/en/products/ada4412-3arqz-r7/analog-devices)       
  *

#  Analog DevicesADA4412-3ARQZ-R7Active Filters
Active Filter Triple Low Pass 6th Order 36MHz 20-Pin QSOP T/R
[Download Datasheet](https://static6.arrow.com/aropdfconversion/e820b3db3594ebc84bdda8102441c59ddc0ae8c6/117112467ada4412_3_0.pdf)
[Symbols and Footprints](https://www.arrow.com/en/products/ada4412-3arqz-r7/analog-devices)
[](https://www.arrow.com/en/manufacturers/analog-devices/amplifiers/active-filters)
Buy OptionsInformation

EU RoHS |  **Compliant**
---|---
ECCN (US) |  **EAR99**
Part Status |  **Active**
HTS |  **8542.39.00.20**
SVHC |  **Yes**
Automotive |  **No**
PPAP |  **No**
Type |  **Low Pass Filter**
Maximum Order |  **6th**
Number of Circuits |  **3**
Cut-Off Frequency Range |  ** >=6MHz **
Cut-Off Frequency |  **36MHz**
Minimum Single Supply Voltage (V) |  **4.5**
Maximum Single Supply Voltage (V) |  **12**
Typical Single Supply Voltage (V) |  **5**
Minimum Dual Supply Voltage (V) |  **±2.25**
Maximum Dual Supply Voltage (V) |  **±6**
Typical Dual Supply Voltage (V) |  **±5**
Power Supply Type |  **Single|Dual**
Minimum Operating Temperature (°C) |  **-40**
Maximum Operating Temperature (°C) |  **85**
Packaging |  **Tape and Reel**
Mounting |  **Surface Mount**
Package Height |  **1.65(Max) mm**
Package Width |  **3.91 mm**
Package Length |  **8.66 mm**
PCB changed |  **20**
Standard Package Name |  **SO**
Supplier Package |  **QSOP**
Pin Count |  **20**
Lead Shape |  **Gull-wing**
Say goodbye to signals fading out by implementing this ADA4412-3ARQZ-R7 OP amp circuits manufactured from Analog Devices. Have a weak signal? Adopt this ADA4412-3ARQZ-R7 preamplifier from Analog Devices in your design. This part has a minimum operating temperature of -40 °C and a maximum of 85 °C. This product will be shipped in tape and reel packaging for quick mounting and safe delivery.        
EDA / CAD Models |
  * **[ADA4412-3ARQZ-R7 by Ultra Librarian](https://www.arrow.com/en/products/ada4412-3arqz-r7/analog-devices)**
  * [![Request Free CAD Models](https://arrow.componentsearchengine.com/icon.php?mna=Analog%20Devices&mpn=ADA4412-3ARQZ-R7&lbl=1&lbc=000000&lang=en&q3=1)](javascript:loadPartDiv\('Analog%20Devices','ADA4412-3ARQZ-R7','arrow','1','zip','0','','en','1',''\))


---|---
##  2,133 parts: Ships tomorrow
Quantity  Increments of 1  Minimum 1
Buy
Total$1.35Price for 1
  * [](https://www.arrow.com/en/products/ada4412-3arqz-r7/analog-devices)       


  * Service Fee $7.00
###  Arrow Reel

**Ships from:**
    United States of America

**Date Code:**
    1616+

**Manufacturer Lead Time:**
    10 weeks

**Minimum Of :**
    1

**Maximum Of:**
    2133

**Country Of origin:**
    Malaysia
    * Price: **$1.347**
    1. Spliced leader/trailer tape per EIA standards Leader tape:400mm=15.75'; Trail tape:160mm=6.3' [more information ](https://www.arrow.com/arrow-services/breaking-tape-and-reel)
  * ###  Cut Strips

**Ships from:**
    United States of America

**Date Code:**
    1616+

**Manufacturer Lead Time:**
    10 weeks

**Country Of origin:**
    Malaysia
    * In Stock: **2,133 parts**
    * Price: **$1.347**
    1. 1+$1.347010+$1.326025+$1.3050100+$1.2840250+$1.2630500+$1.24301000+$1.2220


## Design AI-powered medical devices
Explore system design tips, part recs and AI insights to help you build faster, safer diagnostic and therapy solutions—all in Arrow’s latest white paper.       
[GET STARTED](https://www.arrow.com/en/research-and-events/articles/medical-diagnostics-whitepaper)
## Arrow Newsletters: Subscribe Now and Save 10%
[Sign Up](https://www.arrow.com/en/campaigns/arrow-email-signup)
### Connect with Electronic Components
[Facebook](https://www.facebook.com/ArrowDotCom)[LinkedIn](https://www.linkedin.com/company/arrow-components)[Instagram](https://www.instagram.com/arrowcomponents/)[YouTube](https://www.youtube.com/channel/UCPyQ-SpXmUVEyEzC_4s4pQA)
[Contact Us](https://www.arrow.com/en/support/contact-support/contact-arrow)    
Contact and Support
  * [Contact Arrow](https://www.arrow.com/en/support/contact-support/contact-arrow)
  * [FAQs](https://www.arrow.com/en/support/contact-support/faqs)
  * [Find an Arrow Office](https://www.arrow.com/en/support/contact-support/find-an-arrow-office)
  * [Shipping Information](https://www.arrow.com/en/support/contact-support/shipping)
  * [Tariff Support](https://www.arrow.com/en/support/tariff-support/tariff-summary)
  * [Arrow Vendor Registration](https://www.arrow.com/en/support/contact-support/arrow-vendor-registration)
  * [Return Policy](https://www.arrow.com/en/legal/terms-and-conditions-of-sale)
  * [Accessibility](https://www.arrow.com/en/legal/website-accessibility-notice)
  * [Sitemap](https://www.arrow.com/en/sitemap)


Programs and Partners
  * [ArrowSphere](https://www.arrow.com/globalecs/na/platforms/arrowsphere/)    
  * [MyArrow™](https://my.arrow.com/login)
  * [Electronic Components API](https://developers.arrow.com/api/)
  * [Verical](https://www.verical.com/)


Product Categories
  * [Amplifiers](https://www.arrow.com/en/categories/amplifiers)
  * [LEDs and LED Lighting](https://www.arrow.com/en/categories/leds-and-led-lighting)
  * [Development Kits and Tools](https://www.arrow.com/en/categories/kits-and-tools/development-kits-and-tools)
  * [Sensors](https://www.arrow.com/en/categories/sensors)
  * [Relays](https://www.arrow.com/en/categories/relays)
  * [Memory](https://www.arrow.com/en/categories/memory)
  * [Resistors](https://www.arrow.com/en/categories/resistors)
  * [Wire and Cable](https://www.arrow.com/en/categories/wire-and-cable)        
  * [All Categories](https://www.arrow.com/en/product-category-sitemap)


Manufacturers
  * [Amphenol](https://www.arrow.com/en/manufacturers/amphenol)
  * [Analog Devices](https://www.arrow.com/en/manufacturers/analog-devices)     
  * [Infineon Technologies AG](https://www.arrow.com/en/manufacturers/infineon-technologies-ag)
  * [Molex](https://www.arrow.com/en/manufacturers/molex)
  * [onsemi](https://www.arrow.com/en/manufacturers/on-semiconductor)
  * [Silicon Labs](https://www.arrow.com/en/manufacturers/silicon-labs)
  * [STMicroelectronics](https://www.arrow.com/en/manufacturers/stmicroelectronics)
  * [TE Connectivity](https://www.arrow.com/en/manufacturers/te-connectivity)   


Verticals & Trends
  * [Aerospace & Defense](https://www.arrow.com/en/aerospace-and-defense)       
  * [Automotive/Transportation](https://www.arrow.com/en/transportation)        
  * [Energy Storage Systems](https://www.arrow.com/en/energy-storage-systems)   
  * [EV Charging](https://www.arrow.com/en/ev-charging)
  * [Green Infrastructure](https://www.arrow.com/en/green-infrastructure)       
  * [Lighting](https://www.arrow.com/en/lighting)
  * [Medical & Healthcare](https://www.arrow.com/en/medical)
  * [Renewable Energy](https://www.arrow.com/en/renewable-energy)
  * [Robotics](https://www.arrow.com/en/robotics)


[![Arrow Five Years Out](https://static4.arrow.com/-/media/arrow/images/arrow-logo/logo-arrow-five-years-out.svg)](https://www.arrow.com/en/)
Businesses
  * [Electronic Components](https://www.arrow.com/en/components)
  * [Enterprise Computing Solutions](https://www.arrow.com/globalecs/)
  * [Intelligent Solutions](https://www.arrow.com/ais/)


About
  * [Careers](https://careers.arrow.com%20)
  * [Company](https://www.arrow.com/company)
  * [Investor Relations](http://investor.arrow.com/phoenix.zhtml?c=85834&p=irol-irhome)
  * [Newsroom](https://news.fiveyearsout.com/newsroom/default.aspx)


Connect with Arrow
[LinkedIn](https://www.linkedin.com/company/arrow-electronics)[YouTube](https://www.youtube.com/user/ArrowFiveYearsOut)[Facebook](https://www.facebook.com/arrowfiveyearsout)[Instagram](https://www.instagram.com/arrowelectronics/)[Weibo Social](http://weibo.com/arrowasia)[Wechat Social](https://www.arrow.com/-/media/arrow/Images/icons/arrow_wechat_qr1.jpeg)
  * [ Privacy Center](https://www.arrow.com/en/privacy-center)
  * [ Terms and Conditions](https://www.arrow.com/en/legal/terms-of-use)        
  * [ Cookie Policy](https://www.arrow.com/en/legal/cookie-policy)


© 2025 Arrow Electronics, Inc. All rights reserved
    """
    
    # Initialize the extractor
    print("🚀 Initializing Product Info Extractor...")
    extractor = ProductInfoExtractor()
    
    # Extract product information
    print("\n🔍 Processing product data...")
    result = extractor.extract_product_info(input_text)
    
    # Display results
    print("\n" + "="*60)
    print("📦 EXTRACTED PRODUCT INFORMATION")
    print("="*60)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    print("="*60)
    
    # Save to file
    extractor.save_to_file(result)
    
    return result


if __name__ == "__main__":
    # You might need to set up your Hugging Face token
    # os.environ["HUGGINGFACEHUB_API_TOKEN"] = "your_token_here"
    
    result = main()