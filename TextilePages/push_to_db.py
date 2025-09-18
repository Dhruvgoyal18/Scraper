import json
import uuid
from datetime import datetime
import logging
import psycopg2


logging.basicConfig(
    filename='existing_organizations.log',
    level=logging.INFO,
    format='%(asctime)s - %(message)s'
)


def get_db_connection():
    """
    Establishes a connection to the PostgreSQL database.
    Replace the placeholder values with your actual database credentials.
    These details can be found in your pgAdmin4 server settings.
    """
    try:
        conn = psycopg2.connect(
            dbname="CommonDB",  # The name of your database
            user="postgres",          # Your PostgreSQL username
            password="Pokey@09",      # Your PostgreSQL password
            host="localhost",              # Or the IP address of your server
            port="5432"                    # The default port for PostgreSQL
        )
        # print("Database connection successful.")
        return conn
    except psycopg2.OperationalError as e:
        # print(f"Could not connect to the database: {e}")
        return None

def delete_arrow_organizations(conn):
    """
    Deletes all rows from product_master_organization where Comment is 'Arrow'.
    """
    query = """
        DELETE FROM product_master_organization
        WHERE "Comment" = %s;
    """
    try:
        with conn.cursor() as cur:
            cur.execute(query, ('Arrow',))
            deleted_rows = cur.rowcount
            conn.commit()
            logging.info(f"✅ Deleted {deleted_rows} organization(s) where Comment = 'Arrow'.")
            # print("success")
    except Exception as e:
        logging.info(f"❌ Error deleting organizations with Comment = 'Arrow': {e}")


def organization_exists(conn, organization_name, country_of_origin, url):
    """Check if an organization already exists in the database"""

    query = """
        SELECT id, "OrganizationName"
        FROM product_master_organization
        WHERE "OrganizationName" = %s AND "CountryName" = %s
    """
    try:
        with conn.cursor() as cur:
            cur.execute(query, (organization_name, country_of_origin))
            results = cur.fetchall()
            
            if results:
                logging.info(f"Data already present in the database: {organization_name}, {url}",)
                return False
            
            logging.info("No existing data found.")
            return True
        
    except Exception as e:
        logging.error(f"Error fetching products:{url}, {e}")
        return False

def create_organization(conn, suppliers, country_of_origin, org_id):
    """Create a new organization record with UUID"""
    
    org_id = org_id
    current_time = datetime.now()
    OrganizationName = suppliers[1].get('name', '')
    CountryName = country_of_origin
    InsertedAt = current_time
    UpdatedAt = current_time
    Comment = "TextilePages_v1"
    url = suppliers[1].get('url', '')
    deleted = False

    query = """
        INSERT INTO product_master_organization (
            "id", "OrganizationName", "CountryName", 
            "InsertedAt", "UpdatedAt", "Comment", "Deleted"
        ) VALUES (
            %s, %s, %s, %s, %s, %s, %s
        )
    """

    try:
        with conn.cursor() as cur:
            cur.execute(query, (
                org_id,
                OrganizationName,
                CountryName,
                InsertedAt,
                UpdatedAt,
                Comment,
                deleted
            ))
            conn.commit()
            # print("Product inserted successfully.")

    except Exception as e:
        logging.error(f"Error inserting create org:{url}, {e}")
        conn.rollback()

def get_manufacturer_id(conn, company_name, country_of_origin):
    query = """
        SELECT id
        FROM product_master_organization
        WHERE "OrganizationName" = %s AND "CountryName" = %s
    """
    try:
        with conn.cursor() as cur:
            cur.execute(query, (company_name,country_of_origin))
            result = cur.fetchone()
            if result:
                return result[0]  # Return the ID
            else:
                logging.info(f"Manufacturer '{company_name}' not found.")
                return None
    except Exception as e:
        logging.info(f"Error fetching manufacturer ID for '{company_name}': {e}")
        return None

def get_prod_id(conn, manufacturer_id, product_name ,part_number, url):
    query = """
        SELECT id
        FROM product_master_product
        WHERE "ManufacturerId" = %s AND "ProductName" = %s AND "PartNumber" = %s;
    """
    try:
        with conn.cursor() as cur:
            cur.execute(query, (manufacturer_id, product_name, part_number))
            result = cur.fetchone()
            if result:
                return result[0]  # Return the ID
            else:
                logging.info(f"ProductId for manufacturar Id: '{manufacturer_id}', ProductName: '{product_name}' and PartNumber: '{part_number}' not found.")
                return None
    except Exception as e:
        logging.info(f"Error fetching manufacturer ID for manufacturar Id: '{manufacturer_id}', ProductName: '{product_name}' and PartNumber: '{part_number}': {e}")
        return None


def check_prod_mast_prod(conn, manufacturer_id, product_id, url):
    """Check if an Product already exists in the database"""

    query = """
        SELECT "OrganizationId", "ProductId"
        FROM product_master_organization_product
        WHERE "OrganizationId" = %s AND "ProductId" = %s;
    """
    try:
        with conn.cursor() as cur:
            cur.execute(query, (manufacturer_id, product_id))
            results = cur.fetchall()
            
            if results:
                logging.info(f"Data already present in the database: {manufacturer_id}, {product_id}, {url}",)
                return False
            
            logging.info("No existing data found.")
            return True
        
    except Exception as e:
        logging.error(f"Error fetching products:{url}, {e}")
        return False



def delete_arrow_product(conn):
    """
    Deletes all rows from product_master_product where Comment is 'Arrow'.
    """
    query = """
        DELETE FROM product_master_product
        WHERE "Comment" = %s;
    """
    try:
        with conn.cursor() as cur:
            cur.execute(query, ('Arrow',))
            deleted_rows = cur.rowcount
            conn.commit()
            logging.info(f"✅ Deleted {deleted_rows} product(s) where Comment = 'Arrow'.")
            # print("success")
    except Exception as e:
        logging.info(f"❌ Error deleting products with Comment = 'Arrow': {e}")


def product_exists(conn, manufacturer_id, productName, part_number, url):
    """Check if an Product already exists in the database"""

    query = """
        SELECT "ProductName", "ManufacturerId", "PartNumber"
        FROM product_master_product
        WHERE "ProductName" = %s AND "ManufacturerId" = %s AND "PartNumber" = %s;
    """
    try:
        with conn.cursor() as cur:
            cur.execute(query, (productName, manufacturer_id, part_number))
            results = cur.fetchall()
            
            if results:
                logging.info(f"Data already present in the database: {productName}, {manufacturer_id}, {part_number}, {url}",)
                return False
            
            logging.info("No existing data found.")
            return True
        
    except Exception as e:
        logging.error(f"Error fetching products:{url}, {e}")
        return False
    
import re

def validate_hts(hts_code):
    print("Original: ", hts_code)
    pattern = r'^\d{4}\.\d{2}\.\d{2}\.\d{2}$'  # 4 digits . 2 digits . 2 digits . 2 digits
    print("pattern: ", pattern)
    if re.fullmatch(pattern, hts_code):
        return hts_code
    return None

def create_hts_classification(conn, item, product_id, classification_id, country_of_origin):

    classification_id = classification_id
    prod_id = product_id
    hts_value = None
    hs_value = None
    
    # value = ''
    # if value and validate_hts(value):
    #     hts_value = value
    #     hs_value = ".".join(hts_value.split('.')[:2])

    country_of_origin = country_of_origin
    source = 'TextilePages_v1'
    inserted_at = datetime.now()
    updated_at = datetime.now()
    deleted = False
    isbol = False

    query = """
        INSERT INTO product_master_hs_hts_classification_details (
            "id", "product_reference_id", "HS", "HTS", "CountryOfOrigin", "Source",
            "InsertedAt", "UpdatedAt", "Deleted", "IsBol"
        ) VALUES (
            %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
        )
    """
    
    try:
        with conn.cursor() as cur:
            cur.execute(query, (
                classification_id,
                prod_id,
                hs_value,
                hts_value,
                country_of_origin,
                source,
                inserted_at,
                updated_at,
                deleted,
                isbol             
            ))
            conn.commit()
            # print("HS HTS Classification Details inserted successfully.")

    except Exception as e:
        logging.error(f'Error inserting hs/hts classification:{item["specifications"]["supplierSpecification"]["ReferenceLinks"][0]}, {e}')
        conn.rollback()



def create_hs_hts(conn, item, product_id, classification_id, country_of_origin):
    hs_hts_id = str(uuid.uuid4())
    hts_value = None
    hs_value = None

    # Safely extract HTS
    # value = ''
    # if value and validate_hts(value):
    #     hts_value = value
    #     hs_value = ".".join(hts_value.split('.')[:2])

    # Optional data
    comment = 'TextilePages_v1'
    deleted = False
    inserted_at = datetime.now()
    updated_at = datetime.now()
    original_hs = ''
    original_hts = ''

    country_of_origin = country_of_origin

    # Query with correct number of placeholders (14 columns)
    query = """
        INSERT INTO product_master_product_hs_hts (
            "id", "OriginalHS", "OriginalHTS", "RecommendedHS", "RecommendedHTS",
            "Comment", "Deleted", "CreatedAt", "UpdatedAt", "OriginalHSSource",
            "OriginalHTSSource", "CountryOfOriginName", "classificationid", "productid"
        ) VALUES (
            %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
        )
    """

    try:
        with conn.cursor() as cur:
            cur.execute(query, (
                hs_hts_id,
                hs_value,
                hts_value,
                hs_value,
                hts_value,
                comment,
                deleted,
                inserted_at,
                updated_at,
                original_hs,
                original_hts,
                country_of_origin,
                classification_id,
                product_id
            ))
            conn.commit()
            # print("HS HTS Classification Details inserted successfully.")

    except Exception as e:
        url = item['url']
        logging.error(f'Error inserting hs/hts: {url} - {e}')
        conn.rollback()


def create_prod_mast_prod(conn, item, manufacturer_id, product_id, association):
    """Create a new organization record with UUID"""
    
    p_m_p_id = str(uuid.uuid4())
    association_type = association
    specification = None
    if association == "MANUFACTURER":
        temp = item.get('detailed_descriptions', {}).get('specifications', {})
        specification = json.dumps(temp)
    else:
        # if len(item['shipper_details']) > 0:
        #     temp = {
        #         **item["shipper_details"][0],
        #         'minimum_order_quantity': item['minimum_order_quantity'],
        #         'minimum_order_quantity_total_price': item['minimum_order_quantity_total_price']
        #     }
        # else:
        #     temp = {
        #         'minimum_order_quantity': item['minimum_order_quantity'],
        #         'minimum_order_quantity_total_price': item['minimum_order_quantity_total_price']
        #     }

        temp = {
            **item.get('product_details', {}).get('details', {}),
            'supplier_url': item.get('product_details', '').get('suppliers', [])[1].get('url', ''),
            'supplier_contact': item.get('product_details', '').get('suppliers', [])[1].get('phone', ''),
            'payment_terms': item.get('product_details', '').get('detailed_descriptions', '').get('payment_terms', ''),
            'payment_info': item.get('product_details', '').get('detailed_descriptions', '').get('payment_info', ''),
            'delivery_info': item.get('product_details', '').get('detailed_descriptions', '').get('delivery_info', ''),
        }
        specification = json.dumps(temp)
        
    deleted = False
    inserted_at = datetime.now()
    updated_at = datetime.now()
    org_id = manufacturer_id
    prod_id = product_id

    query = """
        INSERT INTO product_master_organization_product (
            "id", "AssociationType", "Specifications", "Deleted", 
            "InsertedAt", "UpdatedAt", "OrganizationId", "ProductId"
        ) VALUES (
            %s, %s, %s, %s, %s, %s, %s, %s
        )
    """

    try:
        with conn.cursor() as cur:
            cur.execute(query, (
                p_m_p_id,
                association_type,
                specification,
                deleted,
                inserted_at,
                updated_at,
                org_id,
                prod_id             
            ))
            conn.commit()
            # print("Product Master Org Product inserted successfully.")

    except Exception as e:
        logging.error(f'Error inserting prod_mas_prod:{item["specifications"]["supplierSpecification"]["ReferenceLinks"][0]}, {e}')
        conn.rollback()


def create_product(conn, item, manufacturer_id, prod_id):
    """Create a new organization record with UUID"""
    
    prod_id = prod_id
    prod_name = item["product_name"]
    prod_description = item["product_details"]["detailed_descriptions"]["description"]
    img_link = ",".join(item["product_details"]["images"]["secondary_images"])
    isbol = False
    inserted_at = datetime.now()
    updated_at = datetime.now()
    Comment = "TextilePages_v1"
    deleted = False
    part_number = ''
    manufacturer_id = manufacturer_id

    query = """
        INSERT INTO product_master_product (
            "id", "ProductName", "ProductDescription", "ImageLink", "IsBol", 
            "InsertedAt", "UpdatedAt", "Comment", "Deleted", "PartNumber", "ManufacturerId"
        ) VALUES (
            %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
        )
    """

    try:
        with conn.cursor() as cur:
            cur.execute(query, (
                prod_id,
                prod_name,
                prod_description,
                img_link,
                isbol,
                inserted_at,
                updated_at,
                Comment,
                deleted,
                part_number,
                manufacturer_id                
            ))
            conn.commit()
            # print("Product inserted successfully.")

    except Exception as e:
        logging.error(f'Error inserting create_prod:{item["specifications"]["supplierSpecification"]["ReferenceLinks"][0]}, {e}')
        conn.rollback()

def check_prod_category_master(conn, product_id):
    """
    Check if any row exists with the given product_id in the ProductId column.
    Returns True if exists, else False.
    """
    query = """
        SELECT * FROM product_master_category
        WHERE "ProductId" = %s
    """
    try:
        with conn.cursor() as cur:
            cur.execute(query, (product_id,))
            result = cur.fetchone()
            if result:
                logging.info(f"product_id category already present in the database: {product_id}",)
                return False
            
            logging.info("No existing data found.")
            return True

    except Exception as e:
        # print(f"Error checking product category master: {e}")
        return False

def create_prod_cat_mast(conn, item, cat, subCat, product_id):
    """
    Inserts a new category record into product_master_category table.
    """
    # global create_prod_cat_mast_success, create_prod_cat_mast_fail
    try:
        print(cat, subCat)
        # Generate UUID for primary key
        category_id = str(uuid.uuid4())

        # Extract fields from item
        # location = item.get("location", [])
        primary_category = cat
        subcategory = subCat
        category_hierarchy = json.dumps([cat, subCat])
        # category_hierarchy = json.dumps(location)  # Store as JSON array
        # if len(location) > 0 and (location[1] == "Categories" or location[2] == "Categories"):
        #     if(location[1] == "Categories"):
        #         primary_category = location[2]
        #         subcategory = location[3]
        #     else:
        #         primary_category = location[3]
        #         subcategory = location[4]

        comment = "TextilePages_v1"

        # SQL Insert Query
        query = """
            INSERT INTO product_master_category (
                "id", "PrimaryCategory", "SubCategory", "CategoryHierarchy", "InsertedAt", "UpdatedAt",
                "Comment", "Deleted", "ProductId"
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """

        # Execute insert
        with conn.cursor() as cur:
            cur.execute(query, (
                category_id,
                primary_category,
                subcategory,
                category_hierarchy,
                datetime.now(),
                datetime.now(),
                comment,
                False,
                product_id
            ))
            conn.commit()
            # create_prod_cat_mast_success += 1
            # print("✅ Category inserted successfully.")

    except Exception as e:
        # create_prod_cat_mast_fail += 1
        print(f"❌ Error inserting category for product {product_id}: {e}")




if __name__ == "__main__":

    conn = get_db_connection()
    # delete_arrow_organizations(conn)
    data = []

    with open('textilepages_categories.json', 'r', encoding='utf-8') as file:
        data = json.load(file)

    i = 0
    for main in data["categories"]:
        cat = main.get("category", "null")
        cat_url = main.get("url", "null")
        for subCat in main.get("subcategories", []):
            sub_category = subCat.get("subcategory_name", "null")
            subCat_url = subCat.get("subcategory_url", "null")
            for product in subCat.get("products", []):
                data_json = {
                    "category": cat,
                    "url": cat_url,
                    "sub_category": sub_category,
                    "subcategory_url": subCat_url,
                    "product": product
                }

                i = i + 1
                manufacturer_id = ""
                print(i,data_json["product"]["product_url"])
                country_of_origin = data_json.get("product", {}).get('product_details', {}).get('details', {}).get('Country of Origin', None)
                
                if country_of_origin:
                    country_of_origin = country_of_origin.strip()

                suppliers = data_json.get("product", {}).get('product_details', {}).get('suppliers', [])

                if len(suppliers) < 2:
                    continue

                if organization_exists(conn, suppliers[1].get('name', ''), country_of_origin, suppliers[1].get('url', '')):

                    manufacturer_id = str(uuid.uuid4())
                    create_organization(conn, suppliers, country_of_origin, manufacturer_id)

                else:
                    manufacturer_id = get_manufacturer_id(conn, suppliers[1].get('name', ''), country_of_origin)
                
                product_id = ""
                if suppliers[1].get('name', '') and manufacturer_id:
                    part_number = ''
                    classification_id = ""
                    if product_exists(conn, manufacturer_id, product['product_name'] ,part_number, product["product_url"]):
                        
                        product_id = str(uuid.uuid4())
                        create_product(conn, product, manufacturer_id, product_id)

                        classification_id = str(uuid.uuid4())
                        create_hts_classification(conn, product, product_id, classification_id, country_of_origin)

                        create_hs_hts(conn, product, product_id, classification_id, country_of_origin)
                    else:
                        product_id = get_prod_id(conn, manufacturer_id, product['product_name'] ,part_number, product["product_url"])

                    if check_prod_category_master(conn, product_id):
                        create_prod_cat_mast(conn, product, data_json.get('category', ''), data_json.get('sub_category', ''), product_id)


                    if check_prod_mast_prod(conn, manufacturer_id, product_id, product["product_url"]):
                        # if suppliers[1]['business_type'] == "Manufacturer":
                        create_prod_mast_prod(conn, product, manufacturer_id, product_id, "MANUFACTURER")
                        # elif suppliers[1]['business_type'] == "Supplier":
                        create_prod_mast_prod(conn, product, manufacturer_id, product_id, "SUPPLIER")
