import base64

image_path = r"c:\Users\RGSGSPLPBO\Desktop\Dashboard_live\ramani compass.jpg"
with open(image_path, "rb") as image_file:
    encoded_string = base64.b64encode(image_file.read()).decode("utf-8")
print(encoded_string)