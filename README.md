# Setup Guide

## Prerequisites

- Python 3.12

## Installation

### 1. Install uv

Install `uv` using pip:

```bash
pip install uv
```

### 2. Initialize Project with Python 3.12

If you're starting a new project, initialize it with Python 3.12:

```bash
uv init --python 3.12
```

Or if you're setting up an existing project, specify Python 3.12:

```bash
uv python pin 3.12
```

### 3. Install Dependencies

Add all dependencies from your `requirements.txt`:

```bash
uv add -r requirements.txt
```

### 4. Run the Application

Start the Streamlit app:

```bash
uv run streamlit run streamlit_app.py
```

The application should now be running and accessible in your web browser (typically at `http://localhost:8501`).

## Example Output

Here's an example of the application in action (creating a todo list app) with the different code blocks:

![Application Screenshot](assets/image.png)

## Notes

- Make sure you're using Python 3.12 as recommended
- The UI currently does not update the checklist. Kindly let me know if you wish to see the final version with UI changes. 
- Core functionality works and final code results will be available at the end of the workflow
- **You should see the final generated files in the `output` folder** after the workflow completes

