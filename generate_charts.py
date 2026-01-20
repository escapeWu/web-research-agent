import matplotlib.pyplot as plt
import os

# Set global configuration
plt.rcParams['font.sans-serif'] = ['SimHei']  # For Chinese support
plt.rcParams['axes.unicode_minus'] = False
output_dir = r"C:\Users\m1876\Desktop\project\claude-agent-sdk-demos\research-agent\files\charts"
os.makedirs(output_dir, exist_ok=True)

def plot_historical_returns():
    years = ['2014', '2015', '2016', '2017', '2018', '2019', '2020', '2021', '2022', '2023', '2024']
    returns = [51.66, 5.58, -11.28, 21.77, -25.31, 36.07, 27.21, -5.20, -21.63, -11.38, 12.5]
    colors = ['#e74c3c' if r > 0 else '#2ecc71' for r in returns] # Red for up (CN style), Green for down

    plt.figure(figsize=(12, 6))
    bars = plt.bar(years, returns, color=colors)
    plt.axhline(0, color='black', linewidth=0.8)
    plt.title('沪深300指数年度收益率 (2014-2024)', fontsize=14)
    plt.ylabel('收益率 (%)', fontsize=12)
    plt.grid(axis='y', linestyle='--', alpha=0.7)

    for bar in bars:
        yval = bar.get_height()
        plt.text(bar.get_x() + bar.get_width()/2, yval + (1 if yval > 0 else -4), f'{yval}%', ha='center', va='bottom', fontsize=10)

    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, 'historical_returns.png'))
    plt.close()

def plot_sector_weights():
    labels = ['金融', '工业', '信息技术/通信', '主要消费', '其他']
    sizes = [22.5, 17.5, 13.5, 12.5, 34.0]
    colors = ['#3498db', '#e67e22', '#9b59b6', '#f1c40f', '#95a5a6']

    plt.figure(figsize=(10, 7))
    plt.pie(sizes, labels=labels, autopct='%1.1f%%', startangle=140, colors=colors, explode=(0.05, 0, 0, 0, 0))
    plt.title('沪深300指数行业权重分布 (2025)', fontsize=14)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, 'sector_weights.png'))
    plt.close()

def plot_top_stocks():
    stocks = ['贵州茅台', '宁德时代', '招商银行', '中国平安', '长江电力', '美的集团', '兴业银行', '中际旭创', '紫金矿业', '新易盛'][::-1]
    weights = [3.84, 3.41, 2.89, 2.68, 2.25, 2.06, 1.70, 1.52, 1.41, 1.32][::-1]

    plt.figure(figsize=(10, 7))
    plt.barh(stocks, weights, color='#1abc9c')
    plt.title('沪深300指数前十大权重股 (2025年1月)', fontsize=14)
    plt.xlabel('权重占比 (%)', fontsize=12)
    plt.grid(axis='x', linestyle='--', alpha=0.7)

    for i, v in enumerate(weights):
        plt.text(v + 0.1, i, f'{v}%', va='center', fontsize=10)

    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, 'top_stocks.png'))
    plt.close()

def plot_age_allocation():
    ages = [25, 35, 45, 55, 65]
    stock_alloc = [110 - a for a in ages]
    bond_alloc = [100 - s for s in stock_alloc]

    plt.figure(figsize=(10, 6))
    plt.plot(ages, stock_alloc, marker='o', label='Stocks (Equities)', linewidth=2, color='#e74c3c')
    plt.plot(ages, bond_alloc, marker='s', label='Bonds (Fixed Income)', linewidth=2, color='#3498db')
    plt.title('Age-Based Asset Allocation Strategy (110 - Age Rule)', fontsize=14)
    plt.xlabel('Investor Age', fontsize=12)
    plt.ylabel('Allocation Percentage (%)', fontsize=12)
    plt.legend()
    plt.grid(True, linestyle=':', alpha=0.7)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, 'age_allocation.png'))
    plt.close()

if __name__ == "__main__":
    plot_historical_returns()
    plot_sector_weights()
    plot_top_stocks()
    plot_age_allocation()
    print("All 4 charts generated in files/charts/")
