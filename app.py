import sqlite3
import tempfile
import urllib.parse
import pandas as pd
import requests
import streamlit as st

st.set_page_config(page_title="GitHub SQLite Explorer", layout="wide")

st.title("🗄️ GitHub SQLite Database Explorer")


# Helper function to convert GitHub repository/file URL to Raw URL
def convert_to_raw_url(url: str) -> str:
    """Converts standard GitHub web URLs to raw.githubusercontent.com URLs."""
    url = url.strip()
    if "github.com" in url and "/blob/" in url:
        return url.replace("github.com", "raw.githubusercontent.com").replace(
            "/blob/", "/"
        )
    return url


@st.cache_data(ttl=600, show_spinner=False)
def load_database_from_github(raw_url: str) -> str:
    """Downloads the SQLite file from GitHub and stores it in a temporary file."""
    response = requests.get(raw_url)
    if response.status_code != 200:
        raise Exception(
            f"Failed to fetch database from GitHub. HTTP Status: {response.status_code}"
        )

    # Save bytes to a temporary local SQLite file
    temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=".db")
    temp_file.write(response.content)
    temp_file.close()
    return temp_file.name


# --- Sidebar Inputs ---
st.sidebar.header("📍 Database Configuration")
repo_db_url = st.sidebar.text_input(
    "GitHub DB File URL",
    placeholder="https://github.com/username/repo/blob/main/database.db",
    help="Enter the direct URL to the .db or .sqlite file in your GitHub repo.",
)

if repo_db_url:
    try:
        raw_url = convert_to_raw_url(repo_db_url)
        with st.spinner("Downloading database from GitHub..."):
            db_path = load_database_from_github(raw_url)

        conn = sqlite3.connect(db_path)

        # Tabbed interface for Part 1 & Part 2
        tab1, tab2 = st.tabs(
            ["📋 Part 1: Schema & Tables", "⚡ Part 2: SQL Query Runner"]
        )

        # ==========================================
        # PART 1: READ LIST OF TABLES & SCHEMAS
        # ==========================================
        with tab1:
            st.header("Database Tables & Overview")

            tables_df = pd.read_sql_query(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';",
                conn,
            )

            if tables_df.empty:
                st.warning("No user tables found in this SQLite database.")
            else:
                table_names = tables_df["name"].tolist()
                st.success(
                    f"Found **{len(table_names)}** table(s): `, `.join(table_names)"
                )

                selected_table = st.selectbox(
                    "Select a table to inspect:", table_names
                )

                if selected_table:
                    col1, col2 = st.columns(2)

                    with col1:
                        st.subheader(f"Table Schema: `{selected_table}`")
                        schema_df = pd.read_sql_query(
                            f"PRAGMA table_info('{selected_table}');", conn
                        )
                        st.dataframe(
                            schema_df[["cid", "name", "type", "notnull", "pk"]],
                            use_container_width=True,
                        )

                    with col2:
                        st.subheader(f"Preview First 10 Rows")
                        preview_df = pd.read_sql_query(
                            f"SELECT * FROM '{selected_table}' LIMIT 10;", conn
                        )
                        st.dataframe(preview_df, use_container_width=True)

        # ==========================================
        # PART 2: SQL QUERY RUNNER & DOWNLOAD
        # ==========================================
        with tab2:
            st.header("Execute Custom SQL Queries")

            default_query = (
                f"SELECT * FROM '{table_names[0]}' LIMIT 50;"
                if not tables_df.empty
                else "SELECT 1;"
            )
            user_query = st.text_area("Write SQL Query", value=default_query, height=150)

            if st.button("Run Query", type="primary"):
                try:
                    result_df = pd.read_sql_query(user_query, conn)
                    st.success(
                        f"Query executed successfully! Returned **{len(result_df)}** row(s)."
                    )

                    st.dataframe(result_df, use_container_width=True)

                    # Export to CSV feature
                    csv_data = result_df.to_csv(index=False).encode("utf-8")
                    st.download_button(
                        label="📥 Download Results as CSV",
                        data=csv_data,
                        file_name="query_results.csv",
                        mime="text/csv",
                    )
                except Exception as e:
                    st.error(f"SQL Execution Error: {e}")

        conn.close()

    except Exception as e:
        st.error(f"Error loading database: {e}")
else:
    st.info(
        "👈 Please enter a valid GitHub database URL in the sidebar to get started."
    )
