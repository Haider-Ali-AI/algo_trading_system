# src/data_infrastructure/broker_api.py

import requests
import pandas as pd
import time
import logging
import hmac
import base64
import hashlib
from urllib.parse import urlencode

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class BitgetAPI:
    def __init__(self, api_key, api_secret, api_passphrase, base_url="https://api.bitget.com"):
        self.api_key = api_key
        self.api_secret = api_secret
        self.api_passphrase = api_passphrase
        self.base_url = base_url
        self.session = requests.Session()
        self.session.headers.update({
            'Content-Type': 'application/json',
            'X-BG-API-KEY': self.api_key,
            'X-BG-API-PASSPHRASE': self.api_passphrase,
            'User-Agent': 'Bitget-Python-SDK'
        })
        logger.info(f"BitgetAPI initialized for {base_url}")

    def _generate_signature(self, timestamp, method, request_path, body=''):
        """Generates the HMAC SHA256 signature for Bitget API requests."""
        message = str(timestamp) + method.upper() + request_path + body
        hmac_key = self.api_secret.encode('utf-8')
        signature = hmac.new(hmac_key, message.encode('utf-8'), hashlib.sha256).digest()
        return base64.b64encode(signature).decode('utf-8')

    def _send_request(self, method, path, params=None, data=None):
        """Sends a signed request to the Bitget API."""
        url = f"{self.base_url}{path}"
        timestamp = str(int(time.time() * 1000))
        request_path = path
        if params:
            sorted_params = sorted(params.items())
            query_string = urlencode(sorted_params)
            request_path = f"{path}?{query_string}"

        body = ''
        if data:
            import json
            body = json.dumps(data)
            self.session.headers.update({'Content-Type': 'application/json'})
        else:
            self.session.headers.update({'Content-Type': 'application/x-www-form-urlencoded'})

        signature = self._generate_signature(timestamp, method, request_path, body)

        self.session.headers.update({
            'X-BG-API-TIMESTAMP': timestamp,
            'X-BG-API-SIGN': signature
        })

        try:
            if method.upper() == 'GET':
                # logger.info(f"API Request URL: {url}?{urlencode(params)}") # Removed debug log
                response = self.session.get(url, params=params, timeout=30)
            elif method.upper() == 'POST':
                # logger.info(f"API Request URL: {url}") # Removed debug log
                response = self.session.post(url, json=data, timeout=30)
            else:
                raise ValueError(f"Unsupported HTTP method: {method}")

            response.raise_for_status()
            # logger.info(f"API Response Status Code: {response.status_code}") # Removed debug log
            # logger.info(f"API Response Content: {response.text[:200]}...") # Removed debug log

            return response.json()
        except requests.exceptions.Timeout:
            logger.error(f"Request timed out for {url}: Read timed out. (read timeout=None)")
            logger.info("Retrying in 0.50 seconds...")
            time.sleep(0.5)
            raise
        except requests.exceptions.RequestException as e:
            logger.error(f"Request failed for {url}: {e}")
            raise

    def get_historical_ohlcv(self, symbol: str, timeframe: str, start_time_ms: int, end_time_ms: int) -> pd.DataFrame:
        """
        Fetches historical OHLCV data for a given symbol and timeframe.
        Bitget API Docs: https://bitget.github.io/apidoc/en/spot/#get-candlestick-data
        """
        path = "/api/v2/spot/market/candles"
        logger.info(f"Fetching historical {timeframe} data for {symbol} from {start_time_ms} to {end_time_ms}")

        all_data = []
        fetch_until_time = start_time_ms
        current_fetch_end_time = end_time_ms

        while True:
            params_for_request = {
                'symbol': symbol,
                'granularity': timeframe,
                'endTime': current_fetch_end_time,
                'limit': 100
            }
            params_for_request['startTime'] = max(fetch_until_time, current_fetch_end_time - (params_for_request['limit'] * self._timeframe_to_seconds(timeframe) * 1000))

            try:
                response_data = self._send_request('GET', path, params_for_request)

                if response_data and response_data.get('code') == '00000' and response_data.get('data'):
                    raw_candles = response_data['data']

                    # logger.info(f"[BitgetAPI] Fetched {len(raw_candles)} raw candles.") # Removed debug log
                    # if raw_candles: # Removed debug log
                    #     logger.info(f"[BitgetAPI] First raw candle: {raw_candles[0]}") # Removed debug log
                    #     logger.info(f"[BitgetAPI] Last raw candle: {raw_candles[-1]}") # Removed debug log

                    df = pd.DataFrame(raw_candles, columns=[
                        'timestamp', 'open', 'high', 'low', 'close', 'volume', 'quoteVolume', 'usdtVolume'
                    ])

                    df['timestamp'] = pd.to_datetime(df['timestamp'].astype(int), unit='ms', utc=True)
                    numeric_cols = ['open', 'high', 'low', 'close', 'volume', 'quoteVolume', 'usdtVolume']
                    for col in numeric_cols:
                        df[col] = pd.to_numeric(df[col], errors='coerce')

                    df = df[df['timestamp'].astype(int) * 1000 >= start_time_ms]

                    if df.empty:
                        # logger.info("[BitgetAPI] No new data within the desired range. Breaking pagination.") # Removed debug log
                        break

                    all_data.append(df)

                    if len(raw_candles) < params_for_request['limit']:
                        # logger.info("[BitgetAPI] Less than limit candles received. End of data for this range.") # Removed debug log
                        break

                    current_fetch_end_time = df['timestamp'].min().timestamp() * 1000 - 1
                    # logger.info(f"[BitgetAPI] Next fetch endTime will be: {current_fetch_end_time}") # Removed debug log

                    if current_fetch_end_time <= fetch_until_time:
                        # logger.info("[BitgetAPI] Reached or passed the overall start time. Breaking pagination.") # Removed debug log
                        break
                else:
                    logger.warning(f"[BitgetAPI] No data received or API error for params: {params_for_request}")
                    break

            except Exception as e:
                logger.error(f"Error during paginated data extraction for {symbol} - {timeframe}: {e}")
                break

        if all_data:
            final_df = pd.concat(all_data).drop_duplicates(subset=['timestamp']).sort_values(by='timestamp').reset_index(drop=True)
            logger.info(f"Consolidated {len(final_df)} bars after pagination.")
            return final_df
        else:
            logger.warning(f"No historical data found for {symbol} - {timeframe} in the specified range.")
            return pd.DataFrame()

    def _timeframe_to_seconds(self, timeframe: str) -> int:
        """Converts a timeframe string (e.g., '1min', '1D') to seconds."""
        if timeframe.endswith('min'):
            return int(timeframe.replace('min', '')) * 60
        elif timeframe.endswith('H'):
            return int(timeframe.replace('H', '')) * 3600
        elif timeframe.endswith('D'):
            return int(timeframe.replace('D', '')) * 86400
        else:
            raise ValueError(f"Unsupported timeframe format: {timeframe}")

