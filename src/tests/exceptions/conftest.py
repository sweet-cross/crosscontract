import pandas as pd
import pandera.pandas as pa


class MockSchemaErrors(pa.errors.SchemaErrors):
    """Mock object mimicking pandera.errors.SchemaErrors structure."""

    def __init__(self, failure_cases: pd.DataFrame, data: pd.DataFrame) -> None:
        """Hold the failure cases and data without running the real `__init__`.

        Args:
            failure_cases (pd.DataFrame): The failure cases pandera would report.
            data (pd.DataFrame): The data that was validated.
        """
        self.failure_cases = failure_cases
        self.data = data
