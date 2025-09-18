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


def organization_exists(conn, organization_name, url):
    """Check if an organization already exists in the database"""

    query = """
        SELECT id, "OrganizationName"
        FROM product_master_organization
        WHERE "OrganizationName" = %s
    """
    try:
        with conn.cursor() as cur:
            cur.execute(query, (organization_name,))
            results = cur.fetchall()
            
            if results:
                logging.info(f"Data already present in the database: {organization_name}, {url}",)
                return False
            
            logging.info("No existing data found.")
            return True
        
    except Exception as e:
        logging.error(f"Error fetching products:{url}, {e}")
        return False

def create_organization(conn, org_data):
    """Create a new organization record with UUID"""
    
    org_id = str(uuid.uuid4())
    current_time = datetime.now()
    OrganizationName = org_data["companyName"]
    if org_data["countyOfOrigin"]:
        CountryName = org_data["countyOfOrigin"][0]
    else:
        CountryName = None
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
        logging.error(f"Error inserting product:{url}, {e}")
        conn.rollback()

    


if __name__ == "__main__":

    conn = get_db_connection()
    # delete_arrow_organizations(conn)
    data = []

    with open('final_json_data.json', 'r', encoding='utf-8') as file:
        data = json.load(file)

    org_name = []
    i = 0
    for item in data:
        if item["companyName"] in org_name:
            continue
        print("index: ", i)
        i = i + 1
        if organization_exists(conn, item["companyName"], item["specifications"]["supplierSpecification"]["ReferenceLinks"][0]):
            create_organization(conn, item)
        org_name.append(item["companyName"])
            

            
