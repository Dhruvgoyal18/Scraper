import pandas as pd
import os

def split_csv_into_batches(input_file, output_dir, batch_size=80000):
    # Create output directory if it doesn't exist
    os.makedirs(output_dir, exist_ok=True)

    # Read the CSV in chunks to handle large files
    chunk_iterator = pd.read_csv(input_file, chunksize=batch_size)

    for i, chunk in enumerate(chunk_iterator):
        output_file = os.path.join(output_dir, f"batch_{i+1}.csv")
        chunk.to_csv(output_file, index=False)
        print(f"Saved {output_file} with {len(chunk)} rows")

# Example usage
input_csv_path = "company_product_links(in).csv"         # Replace with your file
output_directory = "csv_batches"         # Output folder
split_csv_into_batches(input_csv_path, output_directory)
