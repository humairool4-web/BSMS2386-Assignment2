BSMS 2386 Streamlit Dashboard

FILES
- app.py: complete dashboard application
- requirements.txt: required Python packages

IMPORTANT
Keep app.py in the same folder as your cleaned CSV file.
The app automatically looks for:
1. cleaned_mgs_yields(1).csv
2. cleaned_mgs_yields.csv
3. benchmark_yields_daily.csv

Your CSV must contain date, tenure and close columns. If it has an instrument column,
the app filters to MGS only.

RUN
1. Open Terminal.
2. Move into this folder:
   cd ~/Desktop/BSMS2386_Assignment2
3. Install packages if needed:
   python -m pip install -r requirements.txt
4. Run:
   python -m streamlit run app.py
5. Open the local address shown in Terminal (usually http://localhost:8501).

The dashboard includes the required yield curve comparison, 3-year and 10-year
time series, slope KPI cards, bond price calculations, working steps, data table,
download button, source/method notes and limitations.

The app does not include the separate 250–300 word trustee advice, AI log and
signed declaration as a replacement for your written report. Those must still
be submitted in the report PDF.
