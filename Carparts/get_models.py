import requests
import json
import os


def fetch_carparts_data(var_value):
    """
    Fetch brand + model data from carparts-cat API.
    """
    url = f"https://web2.carparts-cat.com/SUB/GVS/Manu/ModGrp/5B042EE7A8444792BC4A0B5BB1F27CD7348004/{var_value}/1"

    try:
        response = requests.post(url)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        print(f"Request failed for var={var_value}: {e}")
        return None
    except ValueError:
        print(f"Response for var={var_value} is not valid JSON.")
        return None


def fetch_model_spec(model_spec):
    """
    Fetch detailed model specification from carparts-cat API.
    """
    url = f"https://web2.carparts-cat.com/SUB/GVS/Manu/Mod/Type/5B042EE7A8444792BC4A0B5BB1F27CD7348004/{model_spec}/1"

    try:
        response = requests.post(url)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        print(f"Request failed for model_spec={model_spec}: {e}")
        return None
    except ValueError:
        print(f"Response for model_spec={model_spec} is not valid JSON.")
        return None


if __name__ == "__main__":
    variables = []
    brands = []

    # Load brand IDs and names from JSON file
    with open("brands.json", encoding="utf-8") as f:
        data = json.load(f)
        variables = [item.get("KHerNr") for item in data]
        brands = [item.get("Bez") for item in data]

    # Create output directory
    os.makedirs("output_models", exist_ok=True)

    # Iterate over each brand
    for var, brand in zip(variables, brands):
        print(f"\nFetching data for brand {brand} (var={var}) ...")
        result = fetch_carparts_data(var)

        if not result:
            continue

        # Iterate through all models under the brand
        for model_group in result.get("Models", []):
            for model in model_group.get("Models", []):
                model_spec = model.get("KModNr")
                if not model_spec:
                    continue

                print(f"  -> Fetching model_spec={model_spec} for {model.get('Bez')} ...")
                model_details = fetch_model_spec(model_spec)

                # Attach model details to the model entry
                model["Model_Details"] = model_details

        # Save the enriched result into JSON file
        safe_brand_name = brand.replace("/", "_").replace(" ", "_")
        output_path = os.path.join("output_models", f"Models_{var}_{safe_brand_name}.json")

        with open(output_path, "w", encoding="utf-8") as json_file:
            json.dump(result, json_file, indent=4, ensure_ascii=False)

        print(f"Saved results to {output_path}")
