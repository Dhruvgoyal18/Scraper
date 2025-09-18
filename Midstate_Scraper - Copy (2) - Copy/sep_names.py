import os

def get_completed_brands(path="scraped_data/by_brand/"):

    if not os.path.exists(path):
        print(f"Directory '{path}' does not exist.")
        return []

    completed_brands = []
    for filename in os.listdir(path):
        if filename.endswith(".json"):
            brand_name = os.path.splitext(filename)[0]
            completed_brands.append(brand_name)
    
    return completed_brands

if __name__ == "__main__":
    completed = get_completed_brands()
    if completed:
        print("Completed brands:")
        print(", ".join(completed))
    else:
        print("No completed brands found.")
