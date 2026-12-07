
import logging

from src.loader import load_all_files
from src.validator import validate_all_data
from src.cleaner import clean_all_data, clean_merged_data
from src.merger import merge_dataframes
from src.exporter import export_data
from src.report import generate_report
from src.logging_config import setup_logging


def main():
    logger = setup_logging()

    try:
        logger.info("Starting Excel Data Cleaner")

        # Step 1: Load files
        loaded_data = load_all_files()

        files_processed = len(loaded_data)

        logger.info("Files loaded: %s", files_processed)

        # Step 2: Validate files
        validated_data = validate_all_data(loaded_data)

        logger.info("Data validation completed")

        # Step 3: Clean individual DataFrames
        cleaned_data = clean_all_data(validated_data)

        logger.info("Individual data cleaning completed")

        # Step 4: Count rows before deduplication
        rows_before = sum(
            len(dataframe)
            for dataframe in cleaned_data.values()
        )

        # Step 5: Merge DataFrames
        merged_data = merge_dataframes(cleaned_data)

        logger.info("DataFrames merged")

        # Step 6: Remove duplicates
        final_dataframe = clean_merged_data(merged_data)

        logger.info(
            "Duplicate removal completed. Rows remaining: %s",
            len(final_dataframe)
        )

        # Step 7: Export results
        output_files = export_data(final_dataframe)

        logger.info("Excel and CSV files exported")

        # Step 8: Generate report
        report_path = generate_report(
            files_processed=files_processed,
            rows_before=rows_before,
            final_dataframe=final_dataframe,
            output_files=output_files,
        )

        logger.info("Report generated: %s", report_path)

        print("\nEXCEL DATA CLEANER")
        print("========================")
        print(f"Files processed: {files_processed}")
        print(f"Rows before cleaning: {rows_before}")
        print(f"Rows after cleaning: {len(final_dataframe)}")
        print("\nOutput files:")

        for file_type, file_path in output_files.items():
            print(f"{file_type.upper()}: {file_path}")

        print(f"REPORT: {report_path}")
        print("\nStatus: SUCCESS")

    except Exception:
        logger.exception("Excel Data Cleaner failed")
        raise


if __name__ == "__main__":
    main()
