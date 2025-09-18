import json
import uuid
from datetime import datetime
from config import get_db_connection
import logging


logging.basicConfig(
    filename='existing_organizations.log',
    level=logging.INFO,
    format='%(asctime)s - %(message)s'
)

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
            print("success")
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

def create_organization(conn, org_data, country_of_origin, org_id):
    """Create a new organization record with UUID"""
    
    org_id = org_id
    current_time = datetime.now()
    OrganizationName = org_data["companyName"]
    CountryName = country_of_origin
    InsertedAt = current_time
    UpdatedAt = current_time
    Comment = "Arrow"
    url = org_data["specifications"]["supplierSpecification"]["ReferenceLinks"][0]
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
            print("Product inserted successfully.")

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
            print("success")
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

def create_hts_classification(conn, item, product_id, classification_id, country_of_origin):

    classification_id = classification_id
    prod_id = product_id
    hts_value = None
    hs_value = None
    
    hts_value = item["specifications"]["manufacturerSpecification"].get("hts")
    if hts_value:
        hs_value = ".".join(hts_value.split('.')[:2])

    country_of_origin = country_of_origin
    source = 'Arrow'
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
            print("HS HTS Classification Details inserted successfully.")

    except Exception as e:
        logging.error(f'Error inserting hs/hts classification:{item["specifications"]["supplierSpecification"]["ReferenceLinks"][0]}, {e}')
        conn.rollback()



def create_hs_hts(conn, item, product_id, classification_id, country_of_origin):
    hs_hts_id = str(uuid.uuid4())
    hts_value = None
    hs_value = None

    # Safely extract HTS
    hts_value = item.get("specifications", {}).get("manufacturerSpecification", {}).get("hts")
    if isinstance(hts_value, dict):
        logging.error("HTS value is a dict — skipping this item.")
        return
    if hts_value:
        hs_value = ".".join(hts_value.split('.')[:2])

    # Optional data
    comment = 'Arrow'
    deleted = False
    inserted_at = datetime.now()
    updated_at = datetime.now()
    original_hs = 'Arrow'
    original_hts = 'Arrow'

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
            print("HS HTS Classification Details inserted successfully.")

    except Exception as e:
        url = item.get("specifications", {}).get("supplierSpecification", {}).get("ReferenceLinks", ["Unknown URL"])[0]
        logging.error(f'Error inserting hs/hts: {url} - {e}')
        conn.rollback()


def create_prod_mast_prod(conn, item, manufacturer_id, product_id, association):
    """Create a new organization record with UUID"""
    
    p_m_p_id = str(uuid.uuid4())
    association_type = association
    specification = None
    if association == "MANUFACTURER":
        specification = json.dumps(item["specifications"]["manufacturerSpecification"])
    else:
        specification = json.dumps(item["specifications"]["supplierSpecification"])
        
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
            print("Product Master Org Product inserted successfully.")

    except Exception as e:
        logging.error(f'Error inserting prod_mas_prod:{item["specifications"]["supplierSpecification"]["ReferenceLinks"][0]}, {e}')
        conn.rollback()


def create_product(conn, item, manufacturer_id, prod_id):
    """Create a new organization record with UUID"""
    
    prod_id = prod_id
    prod_name = item["productName"]
    prod_description = item["productDescription"]
    img_link = ",".join(item["imageLinks"])
        
    isbol = False
    inserted_at = datetime.now()
    updated_at = datetime.now()
    Comment = "Arrow"
    deleted = False
    part_number = item["specifications"]["manufacturerSpecification"]["partNumber"]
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
            print("Product inserted successfully.")

    except Exception as e:
        logging.error(f'Error inserting create_prod:{item["specifications"]["supplierSpecification"]["ReferenceLinks"][0]}, {e}')
        conn.rollback()

    


if __name__ == "__main__":

    conn = get_db_connection()
    # delete_arrow_organizations(conn)
    data = []

    with open('final_json_data.json', 'r', encoding='utf-8') as file:
        data = json.load(file)

    i = 0
    for item in data:
        print("index: ", i)
        i = i + 1
        manufacturer_id = ""
        print(item)
        country_of_origin = item.get('countryOfOrigin', [])
        if country_of_origin:
            country_of_origin = country_of_origin[0]
        if organization_exists(conn, item["companyName"], country_of_origin, item["specifications"]["supplierSpecification"]["ReferenceLinks"][0]):
            manufacturer_id = str(uuid.uuid4())
            create_organization(conn, item, country_of_origin, manufacturer_id)
        else:
            manufacturer_id = get_manufacturer_id(conn, item['companyName'], country_of_origin)
        
        product_id = ""
        if item["companyName"] and manufacturer_id:
            part_number = item["specifications"]["manufacturerSpecification"]["partNumber"]
            classification_id = ""
            if product_exists(conn, manufacturer_id, item['productName'] ,part_number, item["specifications"]["supplierSpecification"]["ReferenceLinks"][0]):
                product_id = str(uuid.uuid4())
                create_product(conn, item, manufacturer_id, product_id)
                classification_id = str(uuid.uuid4())
                create_hts_classification(conn, item, product_id, classification_id, country_of_origin)
                create_hs_hts(conn, item, product_id, classification_id, country_of_origin)
            else:
                product_id = get_prod_id(conn, manufacturer_id, item['productName'] ,part_number, item["specifications"]["supplierSpecification"]["ReferenceLinks"][0])

            
            if check_prod_mast_prod(conn, manufacturer_id, product_id, item["specifications"]["supplierSpecification"]["ReferenceLinks"][0]):
                create_prod_mast_prod(conn, item, manufacturer_id, product_id, "MANUFACTURER")
                create_prod_mast_prod(conn, item, manufacturer_id, product_id, "SUPPLIER")
