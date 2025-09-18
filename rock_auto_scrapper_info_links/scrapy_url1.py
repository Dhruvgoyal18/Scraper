import requests
from bs4 import BeautifulSoup
import json
import re
from bs4.element import Tag


def extract_header(soup):
    try:
        header = soup.find('title')
        if header:
            clean_header = header.get_text(strip=True).replace("More Information for ", "")
            parts = clean_header.split()
            if len(parts) >= 2:
                brand = parts[-2]
                part_number = parts[-1]
                return brand, part_number
            
    except Exception as e:
        print(f"Error extracting header: {e}")
    return None


def extract_header_description(soup):
    try:
        header = soup.find('table', class_='bdydesc')
        if header:
            return header.get_text(strip=True)
    except Exception as e:
        print(f"Error extracting header description: {e}")
    return None


def extract_product_description(soup):
    try:
        section = soup.find('section', {'aria-label': lambda x: x and x.startswith('More Information for')})
        if section:
            description_parts = []
            for elem in section.contents:
                if isinstance(elem, Tag) and elem.get('class') == ['mil-spacer']:
                    break

                if isinstance(elem, str):
                    description_parts.append(elem.strip())

                elif hasattr(elem, 'get_text'):
                    description_parts.append(elem.get_text(strip=True))
            return ' '.join(filter(None, description_parts)).strip()
    except Exception as e:
        print(f"Error extracting product description: {e}")
    return None


def extract_comparison_chart(soup):
    try:
        # Find the table by checking if it contains the expected header
        table = soup.find('table', {'border': '1'})
        if not table:
            return []

        # Extract headers
        headers = []
        header_row = table.find('tr')
        if not header_row:
            return []

        for th in header_row.find_all(['td', 'th']):
            headers.append(th.get_text(strip=True))

        # Extract data rows (skip the header)
        data = []
        for row in table.find_all('tr')[1:]:
            # Ignore nested <tr> used incorrectly
            if not row.find_all('td'):
                continue

            cells = row.find_all('td')
            if len(cells) != len(headers):
                continue  # skip malformed rows

            row_data = {}
            for header, cell in zip(headers, cells):
                row_data[header] = cell.get_text(strip=True)
            data.append(row_data)

        return data

    except Exception as e:
        print(f"Error extracting comparison chart: {e}")
        return []


def extract_part_information_changed(soup):
    try:
        # Step 1: Find the comparison chart table
        comparison_table = soup.find('table', {'border': '1'})
        if not comparison_table:
            print("Comparison table not found.")
            return None

        # Step 2: Get the two mil-spacer divs after the table
        first_spacer = comparison_table.find_next('div', class_='mil-spacer')
        second_spacer = first_spacer.find_next('div', class_='mil-spacer')

        if not first_spacer or not second_spacer:
            print("Could not locate spacer divs properly.")
            return None

        # Step 3: Iterate through content between spacers
        current = first_spacer.find_next_sibling()
        title = ""
        description = ""
        points = []
        note = ""

        while current and current != second_spacer:
            if isinstance(current, Tag):
                if current.name == 'div' and not title:
                    title = current.get_text(separator=' ', strip=True)

                elif current.name == 'ul':
                    for li in current.find_all('li'):
                        text = li.get_text(separator=' ', strip=True)
                        if text:
                            points.append(text)

                elif current.name == 'i':
                    note = current.get_text(strip=True)

                else:
                    text = current.get_text(separator=' ', strip=True)
                    if text and not description and text != title:
                        description = text

            current = current.find_next_sibling()

        return {
            "title": title,
            "description": description,
            "points": points,
            "note": note
        }

    except Exception as e:
        print(f"Error extracting part information: {e}")
        return None


def extract_warning_information(soup):
    try:
        all_spacers = soup.find_all('div', class_='mil-spacer')
        warnings = []

        # Loop through spacer pairs
        for i in range(len(all_spacers) - 1):
            first = all_spacers[i]
            second = all_spacers[i + 1]

            # Look between spacer i and spacer i+1
            current = first.find_next_sibling()
            while current and current != second:
                if isinstance(current, Tag) and current.name == 'i':
                    text = current.get_text(strip=True)
                    if text.startswith("Attention California Customers"):
                        warnings.append(text)
                current = current.find_next_sibling()

        if warnings:
            return {"warnings": warnings}
        return None

    except Exception as e:
        print(f"Error extracting California warnings: {e}")
        return None


def extract_oem_numbers(soup):
    try:
        oem_section = soup.find('section', attrs={'aria-label': 'Alternate/OEM Part Number(s)'})
        if not oem_section:
            return None

        # Get all <span> parts: visible and hidden
        visible_text = ''
        hidden_text = ''
        for elem in oem_section.contents:
            if isinstance(elem, str):
                visible_text += elem
            elif isinstance(elem, Tag) and elem.name == "span" and "altpartsshowhidealternate" in elem.get("class", []):
                if "ra-hide" in elem.get("class", []):
                    hidden_text += elem.get_text(" ", strip=True)
        
        # Combine visible and hidden text
        combined_text = (visible_text + ' ' + hidden_text).strip()

        # Clean and split into list of OEM numbers
        if "OEM / Interchange Numbers:" in combined_text:
            combined_text = combined_text.replace("OEM / Interchange Numbers:", "").strip()

        # Extract numbers, split by commas
        oem_numbers = [num.strip() for num in combined_text.split(',') if num.strip()]

        return {"oem_numbers": oem_numbers}

    except Exception as e:
        print(f"Error extracting OEM numbers: {e}")
        return None


# def extract_warranty_info(soup):
#     try:
#         warranty_section = soup.find('section', attrs={'aria-label': 'Warranty Information'})
#         if not warranty_section:
#             return None

#         # Get the full text and clean it
#         text = warranty_section.get_text(strip=True)
#         print(text)
#         # Optional: strip prefix if present
#         if "Warranty Information:" in text:
#             text = text.split("Warranty Information:", 1)[-1].strip()

#         return {"warranty_info": text}

#     except Exception as e:
#         print(f"Error extracting warranty information: {e}")
#         return None

def extract_warranty_info(soup):
    try:
        section = soup.find("section", attrs={"aria-label": "Warranty Information"})
        if not section:
            return None

        # Replace <br> tags with newline explicitly
        for br in section.find_all("br"):
            br.insert_after("\n")

        # Get raw text and split into cleaned lines
        raw_text = section.get_text(separator="\n")
        lines = [line.strip() for line in raw_text.split("\n") if line.strip()]

        warranty_data = {}

        # Extract provider from the first line (before 'Warranty Information:')
        for line in lines:
            if "warranty information" in line.lower():
                warranty_data["provider"] = line.split("Warranty")[0].strip()
                break

        # Extract duration (next line or any matching)
        for line in lines:
            if any(x in line.lower() for x in ["month", "months", "year", "years", "lifetime", "limited"]):
                warranty_data["duration"] = line.strip()
                break

        return warranty_data if warranty_data else None

    except Exception as e:
        print(f"Error extracting warranty info: {e}")
        return None


def extract_image_url(soup, base_url="https://www.rockauto.com"):
    try:
        image_div = soup.find("div", class_="inlineimg_containersizer")
        if image_div:
            img_tag = image_div.find("img")
            if img_tag and img_tag.get("src"):
                image_url = img_tag["src"].strip()
                if image_url.startswith("/"):
                    image_url = base_url + image_url
                return {"image_url": image_url}
        return None
    except Exception as e:
        print(f"Error extracting image URL: {e}")
        return None


def extract_all_image_links(soup):
    """
    Extract all image URLs from an image carousel where images are navigated via JS.
    
    Args:
        soup (BeautifulSoup): Parsed HTML soup of the product page.
        
    Returns:
        list: List of full image URLs.
    """
    try:
        # Step 1: Get the first image element
        first_img_tag = soup.find("img", class_="listing-inline-image")
        if not first_img_tag:
            return []

        first_img_src = first_img_tag.get("src")
        if not first_img_src:
            return []

        # Step 2: Parse image counter like "2 / 5" to get total image count
        counter_tag = soup.find("div", id=re.compile(r"imagecounterdisplay\[\d+\]"))
        if counter_tag:
            counter_text = counter_tag.get_text(strip=True)
            match = re.search(r"\d+\s*/\s*(\d+)", counter_text)
            if match:
                total_images = int(match.group(1))
            else:
                total_images = 1
        else:
            total_images = 1

        # Step 3: Reconstruct image URLs
        base_url = "https://www.rockauto.com"  # Adjust if using elsewhere
        base_path_match = re.match(r"(/info/[^/]+/[^_]+_)\d+\.(jpg|png)", first_img_src)
        
        if not base_path_match:
            return [base_url + first_img_src]

        base_image_path = base_path_match.group(1)
        extension = base_path_match.group(2)

        all_images = [
            f"{base_url}{base_image_path}{str(i).zfill(2)}.{extension}"
            for i in range(1, total_images + 1)
        ]
        return all_images

    except Exception as e:
        print(f"Error extracting image links: {e}")
        return []


def extract_product_specifications(soup):
    """
    Extracts product specifications from a table and formats them as a JSON object.
    
    Args:
        soup (BeautifulSoup): Parsed HTML soup of the product page.
        
    Returns:
        dict: A dictionary with 'product' name and its 'specifications' as key-value pairs.
    """
    try:
        specs_table = soup.find("table", class_="moreinfotable")
        if not specs_table:
            return None
        
        # Extract product name/title from the <th> tag
        product_name = None
        first_row = specs_table.find("tr")
        if first_row and first_row.find("th"):
            product_name = first_row.get_text(strip=True).replace("Specifications", "").strip()

        specifications = {}
        rows = specs_table.find_all("tr")

        for row in rows:
            cells = row.find_all("td")
            if len(cells) == 2:
                key = cells[0].get_text(strip=True)
                value = cells[1].get_text(strip=True)
                specifications[key] = value
        
        if not specifications:
            return None
        
        result = {
            "product": product_name if product_name else "Unknown Product",
            "specifications": specifications
        }

        return result

    except Exception as e:
        print(f"Error extracting specifications: {e}")
        return None


if __name__ == "__main__":
    # This is the example URL on which the functions are created and tested
    # url = "https://www.rockauto.com/en/moreinfo.php?pk=15689097&cc=0&pt=11389&jsn=34"
    url = "https://www.rockauto.com/en/moreinfo.php?pk=101753&cc=0&pt=1000587&jsn=375"
    response = requests.get(url)
    soup = BeautifulSoup(response.text, 'html.parser')
    header = extract_header(soup)
    print("Extracted Header:")
    # If header is a tuple (brand, part_number), print them separately  
    if header:
        brand, part_number = header
        print(f"Brand: {brand}")
        print(f"Part Number: {part_number}")
    else:
        print("No header found.")


    # Extract and print the header description
    header_description = extract_header_description(soup)
    print("Extracted Header Description:")
    if header_description:
        print(header_description)
    else:
        print("No header description found.")


    # Extract and print the product description
    product_description = extract_product_description(soup)
    print("Extracted Product Description:")
    if product_description:
        print(product_description)
    else:
        print("No product description found.")


    # Extract and print the comparison chart
    comparison_chart = extract_comparison_chart(soup)   
    print("Extracted Comparison Chart:")
    if comparison_chart:
        for row in comparison_chart:
            print(row)
    else:
        print("No comparison chart found.")

    # Extract and print the part information
    part_change_information = extract_part_information_changed(soup)
    print("Extracted Part Information:")
    if part_change_information:
        print(part_change_information)
    else:
        print("No part information found.")

    # Extract and print the warning information
    warning_information = extract_warning_information(soup)
    print("Extracted Warning Information:")
    if warning_information:
        print(warning_information)
    else:
        print("No warning information found.")


    # Extract and print the OEM numbers
    oem_numbers = extract_oem_numbers(soup)
    print("Extracted OEM Numbers:")
    if oem_numbers:
        print(oem_numbers)
    else:
        print("No OEM numbers found.")


    # Extract and print the warranty information
    warranty_info = extract_warranty_info(soup)
    print("Extracted Warranty Information:")
    if warranty_info:
        print(warranty_info)
    else:
        print("No warranty information found.")

    # Extract and print the image URL
    image_info = extract_all_image_links(soup)
    print("Extracted Image URL:")
    if image_info:
        print(image_info)
    else:
        print("No image URL found.")

    # Extract and print the product specifications
    product_specs = extract_product_specifications(soup)
    print("Extracted Product Specifications:")
    if product_specs:
        for key, value in product_specs.items():
            print(f"{key}: {value}")
    else:
        print("No product specifications found.")