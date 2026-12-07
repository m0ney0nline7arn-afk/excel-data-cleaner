
import pandas as pd


def merge_dataframes(data: dict) -> pd.DataFrame:
    """Merge multiple DataFrames into one DataFrame."""

    if not data:
        raise ValueError("No DataFrames provided for merging.")

    for file_name, dataframe in data.items():
        if not isinstance(dataframe, pd.DataFrame):
            raise TypeError(
                f"Invalid data in '{file_name}': expected a DataFrame."
            )

    merged_dataframe = pd.concat(
        data.values(),
        ignore_index=True,
        sort=False
    )

    return merged_dataframe
