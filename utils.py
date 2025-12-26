import pandas as pd

# Helper function to extract first and second name from email
def extract_names_from_email(email):
    if pd.isna(email):
        return "Unknown"
    try:
        local_part = email.split('@')[0]
        names = local_part.replace('.', ' ').replace('_', ' ').split()
        if len(names) >= 2:
            return f"{names[0].capitalize()} {names[1].capitalize()}"
        elif names:
            return names[0].capitalize()
        else:
            return "Unknown"
    except:
        return "Unknown"

def get_most_recent_project_number(df):
    if df.empty:
        return "-----"
    
    valid_project_numbers = df['project_number'].dropna().astype(str).str.strip()
    valid_project_numbers = valid_project_numbers[valid_project_numbers != '']

    if valid_project_numbers.empty:
        return "-----"
    
    raw_project_num = valid_project_numbers.iloc[0]
    try:
        # Attempt to convert to float and then to int to remove .0 if it's a whole number float
        if raw_project_num.replace('.', '', 1).isdigit() and '.' in raw_project_num:
            if float(raw_project_num).is_integer():
                return str(int(float(raw_project_num)))
            else:
                return raw_project_num
        else:
            return raw_project_num
    except ValueError:
        return raw_project_num
