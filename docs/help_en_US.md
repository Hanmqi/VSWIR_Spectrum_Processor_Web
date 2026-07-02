# VSWIR Spectrum Processor Enhanced Help Guide (English)

Applies to: current source version  
Interface language: English  
Project folder: `D:\Projects\VSWIR_Spectrum_Processor_Enhanced`

## 1. Purpose

VSWIR Spectrum Processor Enhanced is a desktop application for visible-shortwave infrared (VSWIR) spectral processing, analysis, visualization, quality control, and reporting.

It is designed for workflows such as:

- Loading and comparing ASD, TXT, CSV, and Excel spectra.
- Selecting which samples are displayed or analyzed.
- Assigning sample groups and plotting spectra by group color.
- Applying breakpoint correction, smoothing, normalization, scatter correction, absorbance conversion, continuum removal, and derivative transforms.
- Extracting one or more absorption peaks.
- Running PCA to inspect sample patterns in component space.
- Exporting spectra, tables, figures, configurations, and HTML reports.

## 2. Start the Application

Install dependencies before first use:

```powershell
cd /d D:\Projects\VSWIR_Spectrum_Processor_Enhanced
py -m pip install -r requirements.txt
```

Start from the command line:

```powershell
cd /d D:\Projects\VSWIR_Spectrum_Processor_Enhanced
py src\main_window.py
```

You can also double-click `run.bat` after dependencies are installed.

## 3. Interface Overview

The application uses a plot-and-table workspace on the left and a workflow panel on the right.

- Menu bar: `File`, `Edit`, `View`, `Workflow`.
- Main plot: displays original spectra, current spectra, peak markers, or PCA plots.
- Result table: displays QC, peak extraction, PCA, and export-ready result tables.
- Right workflow tabs: `1 Data`, `2 Preprocess`, `3 Analyze`, `4 Output`.
- Status message: shows operation status and errors.

The right-side tabs are the main operating flow. A typical run goes from data loading to preprocessing, analysis, and output.

## 4. Data Formats

### 4.1 CSV / Excel

The recommended format is samples as rows and wavelengths as columns. The first column should contain sample names, and the remaining column headers should be numeric wavelengths.

```text
sample,350,351,352,353
sample_1,0.123,0.124,0.126,0.127
sample_2,0.118,0.120,0.121,0.123
```

Notes:

- Wavelength column names must be numeric.
- Sample names must be unique.
- Spectral values should not contain missing values or text.
- Select one CSV or Excel file at a time.

### 4.2 TXT

TXT loading supports one or more `.txt` files. Each file is treated as one sample, and the sample name is taken from the file name.

The loader reads the last numeric value on each line. For common ViewSpecPro-style exports with extra numeric header lines, the application keeps the last 2151 bands and assigns wavelengths starting from 350 nm.

### 4.3 ASD

ASD loading supports one or more `.asd` files. This requires the `specdal` package, which is included in `requirements.txt`.

### 4.4 Metadata

Metadata is used for sample grouping. CSV and Excel files are supported. The file must include at least these two columns:

```text
sample,group
sample_1,Group A
sample_2,Group B
```

The `sample` values must exactly match the loaded spectrum sample names. After loading metadata, spectra are plotted with group-based colors.

## 5. Recommended Workflow

1. Open `1 Data` and click `Load Spectra`.
2. Load metadata or assign groups manually.
3. Use the search box, checkboxes, `Select All`, and `Clear Selection` to choose samples.
4. Click `Run QC` to inspect data quality.
5. Open `2 Preprocess`, set parameters, and apply preprocessing steps.
6. Open `3 Analyze`, enter peak positions and search ranges, then run peak extraction or PCA.
7. Open `4 Output` to export spectra, results, figures, or an HTML report.
8. Use `Save Config` and `Load Config` to reuse common parameters.

## 6. Data Tab

The `Data` tab controls loading, sample selection, and grouping.

- `Load Spectra`: load spectrum files.
- `Original Spectra`: display spectra exactly as loaded.
- `Current Spectra`: display the current preprocessed spectra.
- `Search Samples`: filter the sample list by name.
- `Select All`: select all samples currently visible in the list.
- `Clear Selection`: clear the current sample selection.
- Sample checkboxes: control which spectra are shown and which samples are included in later analysis/export.
- Group input and `Assign Group`: assign the selected samples to a group.
- `Load Metadata`: import sample groups from CSV or Excel.
- `Run QC`: run quality control and show the QC table.

If the plot is too crowded, use the sample checkboxes or search field to display only the samples of interest.

## 7. Preprocess Tab

The `Preprocess` tab contains parameterized preprocessing tools. Operations that replace `Current Spectra` can be reverted with `Undo`, `Redo`, and `Reset`.

### 7.1 Range

- `Plot Min` / `Plot Max`: set the displayed wavelength range.
- `Crop Min` / `Crop Max`: crop the actual spectra to a wavelength range.
- `Resample Start` / `Resample End` / `Resample Step`: resample spectra to a fixed wavelength interval.
- `Crop`: update `Current Spectra` with the cropped spectra.
- `Resample`: update `Current Spectra` with the resampled spectra.

### 7.2 Correction and Smoothing

- `Breakpoints`: breakpoint wavelengths, for example `1000, 1800`.
- `Correct`: apply breakpoint correction, typically used near sensor transition regions.
- `SG Window`: Savitzky-Golay window length. It must be odd.
- `SG Polynomial`: Savitzky-Golay polynomial order. It must be smaller than the window length.
- `Savitzky-Golay`: apply SG smoothing.
- `Moving Avg Window`: moving-average window size.
- `Moving Average`: apply moving-average smoothing.
- `Continuum`: generate and display continuum-removed spectra. This does not replace `Current Spectra`, but the result is used by `Find CR Peaks`.

### 7.3 Transform

- `Normalize`: choose a normalization method.
  - `minmax`: scales each spectrum to 0-1.
  - `max`: scales by the maximum absolute value.
  - `area`: scales by the spectral sum/area.
- `SNV`: standard normal variate transform for reducing scatter effects.
- `MSC`: multiplicative scatter correction using the mean spectrum as the default reference.
- `Absorbance Base`: log base for absorbance conversion: `10`, `2`, or `e`.
- `Absorbance`: convert reflectance to absorbance.
- `1st Derivative` / `2nd Derivative`: display first- or second-derivative spectra. Derivative plots do not replace `Current Spectra`.

### 7.4 History

- `Undo`: revert the previous preprocessing operation that modified `Current Spectra`.
- `Redo`: restore the last undone preprocessing operation.
- `Reset`: return to the originally loaded spectra.

The undo history is cleared whenever new spectra are loaded.

## 8. Analyze Tab

The `Analyze` tab contains peak analysis and PCA.

### 8.1 Peak Analysis

- `Peak Positions`: enter one or more target peak positions, for example `1400,1900,2200`.
- `Search Ranges`: enter search windows, for example `1350-1450,1850-1950,2150-2250`.
- `Shoulder Threshold`: threshold used to check whether continuum-removed peak shoulders are close to the continuum.
- `Find Raw Peaks`: find local minimum reflectance in the current spectra and return peak position and reflectance.
- `Find CR Peaks`: find peaks in continuum-removed spectra and return absorption depth, FWHM, symmetry, and status.

Input rules:

- Separate multiple peak positions with commas or semicolons.
- If one search range is entered, it is reused for all peak positions.
- If multiple search ranges are entered, their count must match the number of peak positions.
- If no search range is entered, the default window is target peak position ±100 nm.

### 8.2 PCA

- `Components`: number of principal components.
- `Center`: mean-center each wavelength band.
- `Scale`: scale each wavelength band by standard deviation.
- `Run PCA`: calculate PCA and plot PC1 vs PC2 scores.

PCA output includes:

- Scores: component scores for each sample.
- Loadings: wavelength loadings for each component.
- Variance: explained variance ratio for each component.

## 9. Output Tab

The `Output` tab handles batch processing, configuration, and export.

- `Run Batch`: run the default batch workflow: breakpoint correction, SG smoothing, continuum removal, QC, and CR peak extraction.
- `Run QC`: run quality control separately.
- `Save Config`: save current parameters to a JSON file.
- `Load Config`: load a previously saved JSON parameter file.
- `Export Spectra`: export current spectra.
- `Export Results`: export result tables. Excel export can include Peak, QC, PCA Scores, PCA Loadings, and PCA Variance sheets when available.
- `Export Figure`: export the current plot.
- `Export Report`: export an HTML report with parameters, QC results, peak results, and the current figure.

## 10. Light and Dark Themes

Use the menu path:

```text
View > Theme > Light
View > Theme > Dark
```

Use the light theme for general processing and screenshots. Use the dark theme for long sessions or low-light environments.

## 11. Troubleshooting

### No curves appear after loading data

Check the following:

- The file format is `.asd`, `.txt`, `.csv`, `.xlsx`, or `.xls`.
- CSV/Excel wavelength headers are numeric.
- At least one sample checkbox is selected.
- The spectral table does not contain missing values or text.

### Why can I load only one file type at a time?

A single load operation must use one format. Do not mix `.asd` and `.txt`, and do not select multiple CSV/Excel files at once.

### Why does Savitzky-Golay fail?

Common causes are:

- `SG Window` is not odd.
- `SG Window` is less than or equal to `SG Polynomial`.
- `SG Window` is larger than the number of wavelength bands.

### Why does a continuum-removed peak show “shoulders not near continuum”?

The search range may not include enough shoulder area on both sides of the absorption feature. Adjust or widen `Search Ranges` so the left and right shoulders are better represented.

### Can preprocessing be undone?

Yes. Operations that modify `Current Spectra`, such as `Crop`, `Resample`, `Correct`, `Savitzky-Golay`, `Moving Average`, `Normalize`, `SNV`, `MSC`, and `Absorbance`, can be reverted with `Undo`. `Continuum` and derivative buttons mainly generate derived views and do not replace `Current Spectra`.

### How do I display only selected spectra?

Use the sample checkboxes in the `Data` tab. You can also filter samples with `Search Samples` and then select or clear only the relevant samples.

## 12. Best Practices

- Keep a separate copy of the raw spectra.
- Run QC before batch processing or peak extraction.
- Visually inspect the target wavelength range before extracting peaks.
- For continuum-removed peak analysis, set search ranges that include the complete absorption feature and both shoulders.
- Save frequently used parameters with `Save Config` to make analyses reproducible.
- When exporting figures for reports or papers, also save the corresponding configuration and result tables.
