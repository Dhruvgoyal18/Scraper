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

def get_manufacturer_id(conn, company_name):
    query = """
        SELECT id
        FROM product_master_organization
        WHERE "OrganizationName" = %s
    """
    try:
        with conn.cursor() as cur:
            cur.execute(query, (company_name,))
            result = cur.fetchone()
            if result:
                return result[0]  # Return the ID
            else:
                logging.info(f"Manufacturer '{company_name}' not found.")
                return None
    except Exception as e:
        logging.info(f"Error fetching manufacturer ID for '{company_name}': {e}")
        return None



def create_product(conn, item, manufacturer_id):
    """Create a new organization record with UUID"""
    
    prod_id = str(uuid.uuid4())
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
        logging.error(f'Error inserting product:{item["specifications"]["supplierSpecification"]["ReferenceLinks"][0]}, {e}')
        conn.rollback()

    


if __name__ == "__main__":

    conn = get_db_connection()
    # delete_arrow_product(conn)
    data = []

    with open('final_json_data.json', 'r', encoding='utf-8') as file:
        data = json.load(file)

    i = 0
    for item in data:
        print("index: ", i)
        i = i + 1
        if item["companyName"]:
            manufacturer_id = get_manufacturer_id(conn, item['companyName'])
            if manufacturer_id:
                part_number = item["specifications"]["manufacturerSpecification"]["partNumber"]
                if product_exists(conn, manufacturer_id, item['productName'] ,part_number, item["specifications"]["supplierSpecification"]["ReferenceLinks"][0]):
                    create_product(conn, item, manufacturer_id)
            

            
