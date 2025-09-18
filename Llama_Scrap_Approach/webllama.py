# from transformers import pipeline
# from datasets import load_dataset
# from huggingface_hub import snapshot_download

# # Download the model and templates
# agent = pipeline("McGill-NLP/Llama-3-8B-Web")
# snapshot_download("McGill-NLP/WebLINX", repo_type="dataset", allow_patterns="templates/*")
# template = open('templates/llama.txt').read()

# # For your specific URL, you would need to format it properly
# url = "https://web2.carparts-cat.com/default.aspx?250=1&14=4&32=0&10=E1BEE86199E74C9C877E38F16A3C8995348004&12=100"


from datasets import load_dataset

# Load the training, validation and test splits
train = load_dataset("McGill-NLP/weblinx", split="train")
val = load_dataset("McGill-NLP/weblinx", split="validation")
test = load_dataset("McGill-NLP/weblinx", split="test")

# Load one of the 4 out-of-domain splits (test_web, test_vis, test_geo, test_cat)
test_web = load_dataset("McGill-NLP/weblinx", split="test_web")