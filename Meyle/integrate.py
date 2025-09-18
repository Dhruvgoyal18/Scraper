import json

with open('product_grps_parts.json', 'r', encoding='utf-8') as f:
    product_grps_parts = json.load(f)

new_product_grps_parts = []

for i in range(0, len(product_grps_parts) - 1, 2):
    part_numbers = product_grps_parts[i].get('part_numbers')
    product_grps_parts[i + 1]['part_numbers'] = part_numbers
    new_product_grps_parts.append(product_grps_parts[i + 1])

with open('product_grps_parts_integrated.json', 'w', encoding='utf-8') as f:
    json.dump(new_product_grps_parts, f, indent=4)

print("Integrated part_numbers")
