import psycopg2
import json

def connect_to_db():
    """
    Establishes a connection to the PostgreSQL database.
    Replace the placeholder values with your actual database credentials.
    These details can be found in your pgAdmin4 server settings.
    """
    try:
        conn = psycopg2.connect(
            dbname="TestDatabase",  # The name of your database
            user="postgres",          # Your PostgreSQL username
            password="Pokey@09",      # Your PostgreSQL password
            host="localhost",              # Or the IP address of your server
            port="5432"                    # The default port for PostgreSQL
        )
        print("Database connection successful.")
        return conn
    except psycopg2.OperationalError as e:
        print(f"Could not connect to the database: {e}")
        return None


def insert_single_product(conn, product):
    if not conn:
        return

    insert_query = """
        INSERT INTO product_data (
            url, location, company_name, part_name, product_name, product_description,
            image_links, country_of_origin, minimum_order_quantity,
            minimum_order_quantity_total_price, total_stock, shipper_details,
            product_technical_specifications, comment
        ) VALUES (
            %s, %s, %s, %s, %s, %s,
            %s, %s, %s,
            %s, %s, %s,
            %s, %s
        )
        ON CONFLICT (url) DO UPDATE SET
        location = EXCLUDED.location,
        company_name = EXCLUDED.company_name,
        part_name = EXCLUDED.part_name,
        product_name = EXCLUDED.product_name,
        product_description = EXCLUDED.product_description,
        image_links = EXCLUDED.image_links,
        country_of_origin = EXCLUDED.country_of_origin,
        minimum_order_quantity = EXCLUDED.minimum_order_quantity,
        minimum_order_quantity_total_price = EXCLUDED.minimum_order_quantity_total_price,
        total_stock = EXCLUDED.total_stock,
        shipper_details = EXCLUDED.shipper_details,
        product_technical_specifications = EXCLUDED.product_technical_specifications,
        comment = EXCLUDED.comment;
    """

    try:
        with conn.cursor() as cur:
            cur.execute(insert_query, (
                product.get("url"),
                product.get("location"),
                product.get("company_name"),
                product.get("part_number"),
                product.get("product_name"),
                product.get("product_description"),
                product.get("image_links"),
                product.get("country_of_origin"),

                # ✅ Extract only the numeric part of 'Minimum 1'
                int(''.join(filter(str.isdigit, product.get("minimum_order_quantity", ""))) or 0),

                product.get("minimum_order_quantity_total_price").replace('$', '').replace(',','') if product.get("minimum_order_quantity_total_price") else None,

                # ✅ Clean up total_stock as it contains comma
                int(product.get("total_stock").replace(",", "") if product.get("total_stock") else 0),

                json.dumps(product.get("shipper_details", [])),
                json.dumps(product.get("product_technical_specifications")),
                "Arrow_v1"
            ))
            conn.commit()
            print("Product inserted successfully.")
    except psycopg2.Error as e:
        print(f"Error inserting product: {e}")
        conn.rollback()


def update_product_row(conn, product_id, scraped_data, success=True):
    if not success:
        return
    query = """
        UPDATE company_products_link
        SET flag = %s
        WHERE product_url = %s;
    """
    try:
        with conn.cursor() as cur:
            cur.execute(query, (
                success,
                product_id
            ))
            conn.commit()
            print(f"✅ Updated product ID {product_id}")
    except Exception as e:
        print(f"❌ Update failed for ID {product_id}: {e}")
        conn.rollback()


if __name__ == "__main__":
    data = []
    conn = connect_to_db()
    print("connected to db")
    with open("textilepages_categories.json", 'r', encoding='utf-8') as file:
        data = json.load(file)

    for item in data:
        insert_single_product(conn, item)
        # update_product_row(conn, item['url'], item, True)