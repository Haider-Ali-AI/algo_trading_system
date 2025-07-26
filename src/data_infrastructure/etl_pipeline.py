# src/data_infrastructure/etl_pipeline.py

import datetime
import logging
import pandas as pd
import os
from dotenv import load_dotenv

from src.data_infrastructure.broker_api import BitgetAPI
from src.data_infrastructure.data_tagging import DataTagger
from src.data_infrastructure.database_manager import DatabaseManager

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Load environment variables at the very beginning of the script
load_dotenv()

class ETLPipeline:
    def __init__(self):
        api_key = os.getenv('BROKER_API_KEY')
        api_secret = os.getenv('BROKER_API_SECRET')
        api_passphrase = os.getenv('BROKER_API_PASSPHRASE')
        base_url = os.getenv('BROKER_BASE_URL')

        self.broker_api = BitgetAPI(api_key, api_secret, api_passphrase, base_url)
        self.data_tagger = DataTagger()

        self.db_manager_timescaledb = DatabaseManager(db_type='timescaledb')
        self.db_manager_duckdb = DatabaseManager(db_type='duckdb')
        logger.info("ETLPipeline initialized.")

    def extract_data(self, symbol: str, timeframe: str, start_time: datetime.datetime, end_time: datetime.datetime) -> pd.DataFrame:
        """Extracts historical OHLCV data from the broker API."""
        logger.info(f"Extracting {timeframe} data for {symbol} from {start_time.isoformat()} to {end_time.isoformat()}...")
        try:
            start_time_ms = int(start_time.timestamp() * 1000)
            end_time_ms = int(end_time.timestamp() * 1000)

            data_df = self.broker_api.get_historical_ohlcv(symbol, timeframe, start_time_ms, end_time_ms)
            logger.info(f"Extracted {len(data_df)} bars.")
            return data_df
        except Exception as e:
            logger.error(f"Error extracting data for {symbol} - {timeframe}: {e}")
            return pd.DataFrame()

    def transform_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """Applies tagging to the raw OHLCV data."""
        logger.info(f"Transforming {len(df)} bars...")
        if df.empty:
            logger.warning("Input DataFrame for transformation is empty.")
            return df
        transformed_df = self.data_tagger.apply_all_tags(df)
        logger.info(f"Transformation complete.")
        return transformed_df

    def load_data(self, df: pd.DataFrame, table_name: str, symbol: str, timeframe: str):
        """Loads transformed data into TimescaleDB and DuckDB."""
        if df.empty:
            logger.warning(f"No data to load for {symbol} - {timeframe}.")
            return

        logger.info(f"Loading {len(df)} bars for {symbol} - {timeframe} into databases...")
        # logger.info(f"DataFrame columns before loading: {df.columns.tolist()}") # Removed debug log
        # logger.info(f"First 5 rows of DataFrame before loading:\n{df.head().to_string()}") # Removed debug log

        try:
            self.db_manager_timescaledb.insert_ohlcv_data(df, table_name)
            logger.info(f"Loaded {len(df)} bars into TimescaleDB for {symbol} - {timeframe}.")

            self.db_manager_duckdb.insert_ohlcv_data(df, table_name)
            logger.info(f"Loaded {len(df)} bars into DuckDB for {symbol} - {timeframe}.")

        except Exception as e:
            logger.error(f"Error loading data for {symbol} - {timeframe}: {e}")
            raise

    def run_historical_etl(self, symbols: list, timeframes: list, start_datetime: datetime.datetime, end_datetime: datetime.datetime):
        """Runs the historical ETL process for specified symbols and timeframes."""
        logger.info(f"Starting historical ETL for symbols: {symbols}, timeframes: {timeframes} from {start_datetime.isoformat()} to {end_datetime.isoformat()}")

        self.db_manager_timescaledb.ensure_ohlcv_table()
        self.db_manager_timescaledb.ensure_hypertable()

        for symbol in symbols:
            for timeframe in timeframes:
                table_name = f"{symbol.lower().replace('usdt', '')}_{timeframe.replace('min', 'm').lower()}_data"
                logger.info(f"Processing {symbol} - {timeframe}...")

                raw_data = self.extract_data(symbol, timeframe, start_datetime, end_datetime)

                if not raw_data.empty:
                    if 'quoteVolume' in raw_data.columns:
                        raw_data.rename(columns={'quoteVolume': 'quote_volume'}, inplace=True)
                    if 'usdtVolume' in raw_data.columns:
                        raw_data.rename(columns={'usdtVolume': 'usdt_volume'}, inplace=True)

                    raw_data['symbol'] = symbol
                    raw_data['timeframe'] = timeframe

                    # logger.info(f"Raw data (with symbol/timeframe/renamed columns) has {len(raw_data)} rows. Columns: {raw_data.columns.tolist()}") # Removed debug log

                    transformed_data = self.transform_data(raw_data)
                    self.load_data(transformed_data, table_name, symbol, timeframe)
                else:
                    logger.warning(f"No raw data extracted for {symbol} - {timeframe}. Skipping transformation and loading.")
        logger.info("Historical ETL complete.")

    def verify_data(self, symbols: list, timeframes: list, start_datetime: datetime.datetime, end_datetime: datetime.datetime):
        """Verifies data in TimescaleDB and DuckDB."""
        logger.info("\n--- Verifying data in TimescaleDB ---")
        for symbol in symbols:
            for timeframe in timeframes:
                table_name = f"{symbol.lower().replace('usdt', '')}_{timeframe.replace('min', 'm').lower()}_data"
                try:
                    fetched_tsdb = self.db_manager_timescaledb.fetch_ohlcv_data_timescaledb(
                        table_name, symbol, timeframe,
                        start_datetime,
                        end_datetime
                    )
                    if not fetched_tsdb.empty:
                        logger.info(f"Fetched {len(fetched_tsdb)} rows from TimescaleDB for {symbol}-{timeframe}.")
                    else:
                        logger.warning(f"No {symbol} {timeframe} data found in TimescaleDB for verification.")
                except Exception as e:
                    logger.error(f"Error verifying data in TimescaleDB for {symbol}-{timeframe}: {e}")

        logger.info("\n--- Verifying data in DuckDB ---")
        for symbol in symbols:
            for timeframe in timeframes:
                table_name = f"{symbol.lower().replace('usdt', '')}_{timeframe.replace('min', 'm').lower()}_data"
                try:
                    fetched_dd = self.db_manager_duckdb.fetch_ohlcv_data_duckdb(
                        table_name, symbol, timeframe,
                        start_datetime,
                        end_datetime
                    )
                    if not fetched_dd.empty:
                        logger.info(f"Fetched {len(fetched_dd)} rows from DuckDB for {symbol}-{timeframe}.")
                    else:
                        logger.warning(f"No {symbol} {timeframe} data found in DuckDB for verification.")
                except Exception as e:
                    logger.error(f"Error verifying data in DuckDB for {symbol}-{timeframe}: {e}")


if __name__ == "__main__":
    etl_pipeline = ETLPipeline()

    current_time_utc = datetime.datetime.now(datetime.timezone.utc)
    test_end_time = current_time_utc
    test_start_time = current_time_utc - datetime.timedelta(hours=2)

    target_symbols = ['BTCUSDT']
    target_timeframes = ['1min']

    try:
        etl_pipeline.run_historical_etl(target_symbols, target_timeframes, test_start_time, test_end_time)
        logger.info("ETL pipeline finished successfully.")
        etl_pipeline.verify_data(target_symbols, target_timeframes, test_start_time, test_end_time)
    except Exception as e:
        logger.error(f"ETL pipeline execution failed: {e}")

