# Dashboard Live

This project is a live dashboard that connects to a database to display data.

## Setup

To run this project, you need to set up your environment as follows:

### 1. Install Dependencies

Install the required Python libraries using pip:

```bash
pip install -r requirements.txt
```

### 2. Set up Environment Variables

This project uses a `.env` file to store database credentials and other environment variables.

1.  Create a file named `.env` in the root of the project.
2.  Add the following environment variable to the `.env` file:

```
DB_CONNECTION_STRING=postgresql://username:password@host:port/database
DB_SCHEMA="schema_name"
POINT_TABLE="layer_name"
LINE_TABLE="layer_name"
POLYGON_TABLE="layer_name"
```

Replace `username`, `password`, `host`, `port`, and `database` with your actual database credentials.

### 3. Run the Application

Once you have installed the dependencies and set up the environment variables, you can run the application using Streamlit:

```bash
streamlit run dashboard_app.py
```
