# VSWIR Spectrum Processor Web

Streamlit web version of VSWIR Spectrum Processor Enhanced.

## Run Locally

```powershell
cd /d D:\Projects\VSWIR_Spectrum_Processor_Web
py -m pip install -r requirements.txt
py -m streamlit run app.py
```

Or double-click `run_web.bat` after dependencies are installed.

## Features

- Upload ASD, TXT, CSV, Excel spectra
- Select displayed/analyzed samples
- Assign groups or import metadata with `sample,group` columns
- Plot original/current/continuum/derivative spectra
- Crop, resample, breakpoint correction, Savitzky-Golay, moving average
- Normalize, SNV, MSC, absorbance conversion
- First and second derivatives with configurable derivative interval
- Undo, redo, reset preprocessing
- Raw peak and continuum-removed peak extraction
- PCA scores, loadings, and variance
- Choose spectra type before export: original, current, continuum-removed, first derivative, or second derivative
- Download spectra, Excel results, PNG figure, HTML report, and JSON config
- Built-in Chinese and English help


## Example Data

Use these files to test the web app quickly:

- `examples/example_spectra.csv`
- `examples/example_metadata.csv`

## Local Network Use

Run this on the host computer:

```powershell
py -m streamlit run app.py --server.address 0.0.0.0 --server.port 8501
```

Other computers on the same network can open:

```text
http://HOST_COMPUTER_IP:8501
```

Windows Firewall may ask for permission the first time.

## Public Website Deployment

For a public website, deploy the project folder to a server or cloud platform that can run Python. Common options:

- Streamlit Community Cloud for simple public demos
- A Windows or Linux cloud server running `streamlit run app.py`
- Docker deployment behind Nginx for a more stable production setup

For private research data, use a private server with authentication instead of a fully public demo.



