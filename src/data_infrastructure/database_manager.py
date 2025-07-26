# src/data_infrastructure/database_manager.py

import duckdb
import psycopg2
from psycopg2 import sql
import pandas as pd
import logging
import datetime
from typing import List, Dict, Any
import os
from dotenv import load_dotenv
import psycopg2.extras # Import for execute_values

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

load_dotenv() # Ensure environment variables are loaded

class DatabaseManager:
    def __init__(self, db_type: str):
        self.db_type = db_type.lower()
        self.timescaledb_conn = None
        self.duckdb_conn = None
        self._connect()
        logger.info(f"DatabaseManager initialized for {self.db_type}.")

    def _connect(self):
        if self.db_type == 'timescaledb':
            try:
                self.timescaledb_conn = psycopg2.connect(
                    host=os.getenv('TIMESCALEDB_HOST'),
                    port=os.getenv('TIMESCALEDB_PORT'),
                    database=os.getenv('TIMESCALEDB_DB'),
                    user=os.getenv('TIMESCALEDB_USER'),
                    password=os.getenv('TIMESCALEDB_PASSWORD')
                )
                self.timescaledb_conn.autocommit = True
                logger.info("Connected to TimescaleDB.")
            except psycopg2.Error as e:
                logger.error(f"Error connecting to TimescaleDB: {e}")
                raise
        elif self.db_type == 'duckdb':
            try:
                self.duckdb_conn = duckdb.connect(database=':memory:', read_only=False)
                logger.info("Connected to DuckDB at :memory:.")
            except duckdb.Error as e:
                logger.error(f"Error connecting to DuckDB: {e}")
                raise
        else:
            raise ValueError(f"Unsupported database type: {self.db_type}")

    def close_connection(self):
        if self.db_type == 'timescaledb' and self.timescaledb_conn:
            self.timescaledb_conn.close()
            logger.info("TimescaleDB connection closed.")
        elif self.db_type == 'duckdb' and self.duckdb_conn:
            self.duckdb_conn.close()
            logger.info("DuckDB connection closed.")

    def ensure_ohlcv_table(self):
        if self.db_type == 'timescaledb':
            with self.timescaledb_conn.cursor() as cur:
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS ohlcv_data (
                        timestamp TIMESTAMPTZ NOT NULL,
                        symbol TEXT NOT NULL,
                        timeframe TEXT NOT NULL,
                        open DOUBLE PRECISION,
                        high DOUBLE PRECISION,
                        low DOUBLE PRECISION,
                        close DOUBLE PRECISION,
                        volume DOUBLE PRECISION,
                        quote_volume DOUBLE PRECISION,
                        usdt_volume DOUBLE PRECISION,
                        is_bullish BOOLEAN,
                        is_bearish BOOLEAN,
                        is_doji BOOLEAN,
                        is_hammer BOOLEAN,
                        is_inverted_hammer BOOLEAN,
                        is_engulfing_bullish BOOLEAN,
                        is_engulfing_bearish BOOLEAN,
                        is_dragonfly_doji BOOLEAN,
                        is_gravestone_doji BOOLEAN,
                        is_marubozu_bullish BOOLEAN,
                        is_marubozu_bearish BOOLEAN,
                        is_spinning_top BOOLEAN,
                        is_shooting_star BOOLEAN,
                        is_morning_star BOOLEAN,
                        is_evening_star BOOLEAN,
                        is_three_white_soldiers BOOLEAN,
                        is_three_black_crows BOOLEAN,
                        PRIMARY KEY (timestamp, symbol, timeframe)
                    );
                """)
            logger.info("OHLCV table ensured in TimescaleDB.")
        elif self.db_type == 'duckdb':
            logger.info("DuckDB OHLCV table will be created on first insert.")
        else:
            logger.warning(f"ensure_ohlcv_table not implemented for {self.db_type}")

    def ensure_hypertable(self):
        if self.db_type == 'timescaledb':
            with self.timescaledb_conn.cursor() as cur:
                cur.execute(f"SELECT count(*) FROM _timescaledb_catalog.hypertable WHERE table_name = 'ohlcv_data';")
                if cur.fetchone()[0] == 0:
                    cur.execute(sql.SQL("SELECT create_hypertable('ohlcv_data', 'timestamp', if_not_exists => TRUE);"))
                    logger.info("OHLCV table converted to hypertable (if not already).")
                else:
                    logger.info("OHLCV table is already a hypertable.")
        else:
            logger.warning(f"ensure_hypertable is only applicable for TimescaleDB, not {self.db_type}.")

    def insert_ohlcv_data(self, df: pd.DataFrame, table_name: str):
        if df.empty:
            logger.warning(f"DataFrame for insert is empty for {self.db_type}.")
            return

        df_to_insert = df.copy()
        df_to_insert['timestamp'] = df_to_insert['timestamp'].dt.tz_localize(None)

        logger.info(f"[{self.db_type}] DataFrame columns before insert: {df_to_insert.columns.tolist()}")
        logger.info(f"[{self.db_type}] First 2 rows of DataFrame before insert:\n{df_to_insert.head(2).to_string()}")
        logger.info(f"[{self.db_type}] Number of rows to insert: {len(df_to_insert)}")

        if self.db_type == 'timescaledb':
            try:
                columns = [
                    'timestamp', 'open', 'high', 'low', 'close', 'volume',
                    'quote_volume', 'usdt_volume', 'symbol', 'timeframe',
                    'is_bullish', 'is_bearish', 'is_doji', 'is_hammer',
                    'is_inverted_hammer', 'is_engulfing_bullish', 'is_engulfing_bearish',
                    'is_dragonfly_doji', 'is_gravestone_doji', 'is_marubozu_bullish',
                    'is_marubozu_bearish', 'is_spinning_top', 'is_shooting_star',
                    'is_morning_star', 'is_evening_star', 'is_three_white_soldiers',
                    'is_three_black_crows'
                ]

                df_ordered = df_to_insert[columns]
                values = [tuple(row) for row in df_ordered.itertuples(index=False)]

                insert_query = sql.SQL("""
                    INSERT INTO ohlcv_data ({}) VALUES %s
                    ON CONFLICT (timestamp, symbol, timeframe) DO NOTHING;
                """).format(sql.SQL(', ').join(map(sql.Identifier, columns)))

                with self.timescaledb_conn.cursor() as cur:
                    psycopg2.extras.execute_values(cur, insert_query, values, page_size=1000)
                logger.info(f"Successfully inserted {len(df_ordered)} rows into TimescaleDB using execute_values.")
            except Exception as e:
                logger.error(f"Error inserting data into TimescaleDB table 'ohlcv_data': {e}")
                raise
        elif self.db_type == 'duckdb':
            try:
                df_to_insert.to_sql(table_name, self.duckdb_conn, if_exists='append', index=False)
                logger.info(f"Inserted {len(df_to_insert)} rows into DuckDB table '{table_name}'.")
            except duckdb.Error as e:
                logger.error(f"Error inserting data into DuckDB table '{table_name}': {e}")
                raise
        else:
            logger.warning(f"insert_ohlcv_data not implemented for {self.db_type}.")

    def fetch_ohlcv_data_timescaledb(self, table_name: str, symbol: str, timeframe: str, start_time: datetime.datetime, end_time: datetime.datetime) -> pd.DataFrame:
        """Fetches OHLCV data from TimescaleDB."""
        if self.db_type != 'timescaledb':
            logger.error("This method is for TimescaleDB only.")
            return pd.DataFrame()

        query_str = """
            SELECT
                timestamp, symbol, timeframe, open, high, low, close, volume,
                quote_volume, usdt_volume, is_bullish, is_bearish, is_doji,
                is_hammer, is_inverted_hammer, is_engulfing_bullish,
                is_engulfing_bearish, is_dragonfly_doji, is_gravestone_doji,
                is_marubozu_bullish, is_marubozu_bearish, is_spinning_top,
                is_shooting_star, is_morning_star, is_evening_star,
                is_three_white_soldiers, is_three_black_crows
            FROM ohlcv_data
            WHERE symbol = %s AND timeframe = %s AND timestamp BETWEEN %s AND %s
            ORDER BY timestamp;
        """
        # --- ADDED DEBUGGING HERE ---
        logger.info(f"[TimescaleDB Fetch] Querying for symbol='{symbol}', timeframe='{timeframe}', start='{start_time}', end='{end_time}'")
        logger.info(f"[TimescaleDB Fetch] SQL Query: {query_str}")
        # --- END ADDED DEBUGGING ---

        try:
            # pd.read_sql handles parameterization directly when given a connection
            df = pd.read_sql(query_str, self.timescaledb_conn,
                             params=(symbol, timeframe, start_time, end_time))
            # --- ADDED DEBUGGING HERE ---
            logger.info(f"[TimescaleDB Fetch] Fetched {len(df)} rows from pd.read_sql.")
            if not df.empty:
                logger.info(f"[TimescaleDB Fetch] First 5 rows fetched:\n{df.head().to_string()}")
            # --- END ADDED DEBUGGING ---
            return df
        except Exception as e:
            logger.error(f"Error fetching data from TimescaleDB: {e}")
            return pd.DataFrame()

    def fetch_ohlcv_data_duckdb(self, table_name: str, symbol: str, timeframe: str, start_time: datetime.datetime, end_time: datetime.datetime) -> pd.DataFrame:
        if self.db_type != 'duckdb':
            logger.error("This method is for DuckDB only.")
            return pd.DataFrame()

        try:
            tables = self.duckdb_conn.execute("SHOW TABLES").fetchdf()
            if table_name not in tables['name'].values:
                logger.warning(f"DuckDB table '{table_name}' does not exist. Returning empty DataFrame.")
                return pd.DataFrame()
        except Exception as e:
            logger.error(f"Error checking DuckDB tables: {e}")
            return pd.DataFrame()

        query = f"""
            SELECT
                timestamp, symbol, timeframe, open, high, low, close, volume,
                quote_volume, usdt_volume, is_bullish, is_bearish, is_doji,
                is_hammer, is_inverted_hammer, is_engulfing_bullish,
                is_engulfing_bearish, is_dragonfly_doji, is_gravestone_doji,
                is_marubozu_bullish, is_marubozu_bearish, is_spinning_top,
                is_shooting_star, is_morning_star, is_evening_star,
                is_three_white_soldiers, is_three_black_crows
            FROM {table_name}
            WHERE symbol = '{symbol}' AND timeframe = '{timeframe}'
              AND timestamp BETWEEN '{start_time.isoformat()}' AND '{end_time.isoformat()}'
            ORDER BY timestamp;
        """
        try:
            df = self.duckdb_conn.execute(query).fetchdf()
            return df
        except duckdb.CatalogException as e:
            logger.error(f"Error fetching data from DuckDB (Catalog Error): {e}")
            return pd.DataFrame()
        except Exception as e:
            logger.error(f"Unexpected error fetching data from DuckDB: {e}")
            return pd.DataFrame()

