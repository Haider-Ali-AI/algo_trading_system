project is a sophisticated Crypto Algorithmic Trading System designed to identify high-probability trade signals using deep learning and provide a real-time, interactive dashboard for monitoring performance and market conditions. It operates with a modern, decoupled architecture, ensuring reliability, scalability, and performance.

🧠 Core Strategy: LSTM Neural Network
The competitive advantage of this system lies in its use of a Long Short-Term Memory (LSTM) neural network to generate signals. LSTMs are a specialized type of Recurrent Neural Network (RNN) that is uniquely suited for analyzing sequential data like financial time series. This allows the model to capture dependencies and uncover complex, non-linear patterns and dependencies in price movement that precede trends. Unlike traditional indicators (like simple moving averages) that struggle with long-term factors, LSTMs can selectively remember and use past information over extended periods. Crucially, the system generates consistent, objective, and high-frequency buy/sell signals without human intervention or emotion.

🏗️ System Architecture and Technology Stack
The project uses a three-tier architecture that separates the core logic from data storage and the user interface. The Core Engine is the decision-maker, built on Python, TensorFlow/Keras, and Pandas, performing complex feature engineering, model inference, and simulated trade execution (Paper Trading). The Data Layer utilizes TimescaleDB (a PostgreSQL extension) for efficient storage and querying of high-frequency OHLCV (candlestick) data, and Parquet files for storing the immutable, compressed trade history log. The Backend API, powered by Python Flask, acts as the data server, providing secure, low-latency endpoints (/api/v1/...) to feed essential metrics to the frontend. Finally, the Frontend Dashboard, built with Streamlit, consumes the Flask API to render the interactive, real-time user interface, charts, and key performance metrics.

📈 Dashboard Key Features (Real-Time Monitoring)
The Streamlit dashboard provides a comprehensive, real-time view of the system's operational status and trading performance:

System Health Status confirms the Engine API is RUNNING and connected to all services.

Account Summary displays real-time Current Cash Balance, Realized P&L, and Total P&L (Realized + Unrealized).

Market Snapshots show the latest price and price delta for monitored crypto assets (e.g., BNBUSDT, SOLUSDT).

Real-Time Visualization plots the model's explicit BUY/SELL signals directly onto the price chart, allowing the user to validate the model's decisions against current market action.

Position Management displays all open positions with unrealized P&L (USD and percentage).

Trade History logs all realized (closed) trades, including entry/exit prices and the final Realized P&L.
