import base64

image_path = "e:\\Projects\\Dashboard_Streamlit\\assets\\ramani compass.jpg"

with open(image_path, "rb") as image_file:
    encoded_string = base64.b64encode(image_file.read()).decode("utf-8")

print(f"data:image/jpeg;base64,{encoded_string}")