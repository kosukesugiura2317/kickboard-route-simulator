# kickboard-route-simulator

## 概要

自動運転キックボードが悪路を避けながら目的地へ向かう経路を探索する、授業用のStreamlitシミュレーターです。

STARTからGOALまでの最短経路探索に加えて、複数地点を巡回して出発地点へ戻るTSP（巡回セールスマン問題）モードを備えています。距離だけを考えた場合と、路面状態を考慮した場合の経路・距離・悪路区間を比較できます。

## グラフ理論との関係

このシミュレーターでは、道路ネットワークを重み付き無向グラフとして扱います。

- 頂点: 出発地点、目的地点、交差点、訪問地点
- 辺: キックボードが走行できる道路
- 辺の重み: 距離と路面状態から計算した走行コスト
- 最短経路探索: NetworkXのDijkstra法による重み付き最短経路
- 巡回経路探索: 第3章の巡回セールスマン問題（TSP）を小規模データ向けに総当たりで計算

使用するコストは次の式です。

```text
cost = distance + alpha * roughness * penalty_scale
```

`alpha` を大きくすると、距離が少し長くなっても砂利や悪路を避けやすくなります。

## 使用技術

- Python 3.11
- Streamlit
- pandas
- NetworkX
- matplotlib

Streamlit Community Cloudで日本語表示が大きく崩れないように、`packages.txt` で `fonts-noto-cjk` を指定しています。

## ローカルでの実行方法

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

ブラウザで表示されたローカルURLを開くとアプリを操作できます。終了するときはターミナルで `Control + C` を押してください。

## Streamlit Community Cloudでの公開方法

1. このプロジェクトをGitHubリポジトリへpushします。
2. Streamlit Community CloudにGitHubアカウントでログインします。
3. `Create app` を選択します。
4. Repositoryに `kickboard-route-simulator` を指定します。
5. Branchに `main` を指定します。
6. Main file pathに `app.py` を指定します。
7. `Deploy` を押します。

公開後、表示されたURLを共有すると、他の人がブラウザからアクセスできます。

## ファイル構成

```text
.
├── app.py
├── nodes.csv
├── roads.csv
├── requirements.txt
├── runtime.txt
├── packages.txt
├── .gitignore
└── README.md
```

- `app.py`: Streamlitアプリ本体
- `nodes.csv`: 地点名とグラフ表示用の座標
- `roads.csv`: 道路、距離、路面状態
- `requirements.txt`: Pythonライブラリ
- `runtime.txt`: Streamlit Community Cloudで使うPythonバージョン
- `packages.txt`: Streamlit Community Cloudで追加するOSパッケージ

## 注意事項

- `nodes.csv` と `roads.csv` は `app.py` と同じフォルダに置いてください。
- `roads.csv` の路面状態は `舗装`、`軽い凹凸`、`砂利`、`悪路` のいずれかにしてください。
- 巡回モードは授業用の小規模モデルとして総当たりでTSPを解くため、訪問地点は7つ以下に制限しています。
- 現在の道路データは架空の課題用データです。実験結果や学校周辺の道路情報に置き換えると、研究・発表内容に合わせやすくなります。
- このシミュレーターは授業用モデルであり、実車の自動運転制御には使用しないでください。
