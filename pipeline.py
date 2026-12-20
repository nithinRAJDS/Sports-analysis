# pipeline.py
from src.extract.extractor import OpenLigaExtractor
from src.transform.transformer import transform_json_files
from src.quality.dq_rules import run_data_quality_checks

def main():
    print("Starting ETL pipeline...")
    
    # Step 1: Extraction
    extractor = OpenLigaExtractor()
    for league in ["bl1", "bl2"]:
        for season in range(2023, 2026):
            count = extractor.fetch_and_save(league, season)
            if count:
                print(f"Extracted {count} matches for {league} {season}")
                
    # Step 2: Transformation
    df = transform_json_files()
    print(f"Transformed {len(df)} total matches.")
    
    # Step 3: Data Quality Validation
    dq_results = run_data_quality_checks(df)
    print("Data Quality Checks:", dq_results)

if __name__ == '__main__':
    main()
