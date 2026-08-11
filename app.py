import itertools
import math
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
import networkx as nx
import pandas as pd
import streamlit as st


st.set_page_config(page_title="悪路回避 経路探索", layout="wide")

st.title("自動運転キックボード：悪路回避 経路探索シミュレーター")
st.caption("距離と路面状態を重みとして、走行コストの小さい経路を探索します。")

BASE_DIR = Path(__file__).resolve().parent


def setup_japanese_font():
    """Streamlit Cloudとローカルの両方で、使える日本語フォントを優先する。"""
    candidates = [
        "Noto Sans CJK JP",
        "Noto Sans JP",
        "IPAexGothic",
        "Hiragino Sans",
        "Yu Gothic",
        "Meiryo",
    ]
    installed_fonts = {font.name for font in fm.fontManager.ttflist}
    for font_name in candidates:
        if font_name in installed_fonts:
            plt.rcParams["font.family"] = font_name
            break
    plt.rcParams["axes.unicode_minus"] = False


def load_csv(filename, required_columns):
    path = BASE_DIR / filename
    if not path.exists():
        st.error(f"必要なCSVファイルが見つかりません: {filename}")
        st.stop()

    try:
        data = pd.read_csv(path)
    except Exception as exc:
        st.error(f"{filename} の読み込みに失敗しました: {exc}")
        st.stop()

    missing = [col for col in required_columns if col not in data.columns]
    if missing:
        st.error(f"{filename} に必要な列がありません: {', '.join(missing)}")
        st.stop()

    return data


setup_japanese_font()

# -----------------------------
# データ読み込み
# -----------------------------
nodes = load_csv("nodes.csv", ["node", "x", "y"])
roads = load_csv("roads.csv", ["from", "to", "distance_m", "surface"])

surface_score = {
    "舗装": 0.0,
    "軽い凹凸": 1.0,
    "砂利": 2.0,
    "悪路": 3.0,
}

unknown_surfaces = sorted(set(roads["surface"]) - set(surface_score))
if unknown_surfaces:
    st.error(
        "roads.csv に未定義の路面状態があります: "
        + ", ".join(unknown_surfaces)
    )
    st.stop()

# -----------------------------
# サイドバー
# -----------------------------
st.sidebar.header("設定")

alpha = st.sidebar.slider(
    "悪路を避ける度合い α",
    min_value=0.0,
    max_value=4.0,
    value=1.5,
    step=0.1,
    help="大きいほど、距離が多少伸びても悪い路面を避けます。",
)

penalty_scale = st.sidebar.slider(
    "路面ペナルティ換算値 [m]",
    min_value=10,
    max_value=100,
    value=50,
    step=5,
    help="路面の悪さ1段階を何m分のコストとして扱うかを決めます。",
)

mode = st.sidebar.radio(
    "モード",
    ["START → GOAL", "複数地点を巡回（TSP）"],
)

# -----------------------------
# グラフ生成
# cost = distance + alpha * surface_score * penalty_scale
# -----------------------------
G = nx.Graph()

pos = {}
for _, row in nodes.iterrows():
    G.add_node(row["node"])
    pos[row["node"]] = (row["x"], row["y"])

for _, row in roads.iterrows():
    roughness = surface_score[row["surface"]]
    cost = row["distance_m"] + alpha * roughness * penalty_scale

    G.add_edge(
        row["from"],
        row["to"],
        distance=float(row["distance_m"]),
        surface=row["surface"],
        roughness=roughness,
        cost=float(cost),
    )


def path_metrics(path):
    distance = 0.0
    rough_distance = 0.0
    cost = 0.0

    for u, v in zip(path[:-1], path[1:]):
        e = G[u][v]
        distance += e["distance"]
        cost += e["cost"]
        if e["roughness"] >= 2:
            rough_distance += e["distance"]

    return distance, rough_distance, cost


def rotate_cycle(cycle, start):
    """閉路をstartから始まる並びに回転する。"""
    if not cycle or start not in cycle:
        return cycle
    # 最後のstartは重複なので一旦除去
    base = cycle[:-1] if cycle[0] == cycle[-1] else cycle[:]
    i = base.index(start)
    rotated = base[i:] + base[:i]
    return rotated + [start]


def exact_tsp_over_required_nodes(required_nodes, start):
    """
    必須地点間の最短経路コストを使い、小規模なので順列総当たりで
    巡回順を求める。各地点間の実道路経路はDijkstraで求める。
    """
    others = [n for n in required_nodes if n != start]

    # 必須地点間の最短コストと実際の経路を先に計算
    pair_cost = {}
    pair_path = {}
    for a, b in itertools.combinations(required_nodes, 2):
        p = nx.shortest_path(G, a, b, weight="cost")
        c = nx.path_weight(G, p, weight="cost")
        pair_cost[(a, b)] = c
        pair_cost[(b, a)] = c
        pair_path[(a, b)] = p
        pair_path[(b, a)] = list(reversed(p))

    best_order = None
    best_cost = math.inf

    for perm in itertools.permutations(others):
        order = [start] + list(perm) + [start]
        c = sum(pair_cost[(a, b)] for a, b in zip(order[:-1], order[1:]))
        if c < best_cost:
            best_cost = c
            best_order = order

    # 巡回順を実際の道路経路へ展開
    expanded = []
    for a, b in zip(best_order[:-1], best_order[1:]):
        segment = pair_path[(a, b)]
        if expanded:
            expanded.extend(segment[1:])
        else:
            expanded.extend(segment)

    return best_order, expanded, best_cost


# -----------------------------
# 経路計算
# -----------------------------
all_nodes = list(nodes["node"])

if mode == "START → GOAL":
    start = st.sidebar.selectbox("出発地点", all_nodes, index=all_nodes.index("START"))
    goal = st.sidebar.selectbox("目的地点", all_nodes, index=all_nodes.index("GOAL"))

    if start == goal:
        st.warning("出発地点と目的地点を別にしてください。")
        st.stop()

    route = nx.shortest_path(G, start, goal, weight="cost")
    order_text = " → ".join(route)
    route_title = "選択された経路"

else:
    default_visits = [n for n in ["B", "D", "F"] if n in all_nodes]
    start = st.sidebar.selectbox("出発・帰着地点", all_nodes, index=all_nodes.index("START"))
    candidates = [n for n in all_nodes if n != start]

    visits = st.sidebar.multiselect(
        "必ず訪れる地点",
        candidates,
        default=[n for n in default_visits if n in candidates],
        help="計算量を抑えるため、3〜6地点程度がおすすめです。",
    )

    if len(visits) < 2:
        st.warning("巡回モードでは、訪問地点を2つ以上選んでください。")
        st.stop()

    if len(visits) > 7:
        st.warning("この教材版は総当たりでTSPを解くため、訪問地点は7つ以下にしてください。")
        st.stop()

    required = [start] + visits
    visit_order, route, _ = exact_tsp_over_required_nodes(required, start)
    order_text = " → ".join(visit_order)
    route_title = "TSPで求めた訪問順"


distance, rough_distance, total_cost = path_metrics(route)

# 距離だけを重みにした比較ルート
if mode == "START → GOAL":
    baseline_route = nx.shortest_path(G, start, goal, weight="distance")
    baseline_distance, baseline_rough, baseline_cost = path_metrics(baseline_route)
else:
    # 比較用：α=0相当の別グラフ
    G_distance = nx.Graph()
    for u, v, d in G.edges(data=True):
        G_distance.add_edge(u, v, distance=d["distance"])

    # 必須地点の距離最短巡回を同様に総当たり
    required = [start] + visits
    others = visits
    pair_dist = {}
    pair_path_dist = {}
    for a, b in itertools.combinations(required, 2):
        p = nx.shortest_path(G_distance, a, b, weight="distance")
        c = nx.path_weight(G_distance, p, weight="distance")
        pair_dist[(a, b)] = c
        pair_dist[(b, a)] = c
        pair_path_dist[(a, b)] = p
        pair_path_dist[(b, a)] = list(reversed(p))

    best_order_d = None
    best_d = math.inf
    for perm in itertools.permutations(others):
        order = [start] + list(perm) + [start]
        c = sum(pair_dist[(a, b)] for a, b in zip(order[:-1], order[1:]))
        if c < best_d:
            best_d = c
            best_order_d = order

    baseline_route = []
    for a, b in zip(best_order_d[:-1], best_order_d[1:]):
        seg = pair_path_dist[(a, b)]
        baseline_route.extend(seg if not baseline_route else seg[1:])

    baseline_distance, baseline_rough, baseline_cost = path_metrics(baseline_route)


# -----------------------------
# 描画
# -----------------------------
left, right = st.columns([1.6, 1])

with left:
    fig, ax = plt.subplots(figsize=(9, 6))

    nx.draw_networkx_nodes(G, pos, node_size=900, ax=ax)
    nx.draw_networkx_labels(G, pos, font_size=9, ax=ax)

    # 全道路
    nx.draw_networkx_edges(G, pos, width=1.5, alpha=0.35, ax=ax)

    # 選択経路を太く
    route_edges = list(zip(route[:-1], route[1:]))
    nx.draw_networkx_edges(G, pos, edgelist=route_edges, width=5, ax=ax)

    # 距離・路面ラベル
    labels = {}
    for u, v, d in G.edges(data=True):
        labels[(u, v)] = f'{int(d["distance"])}m\n{d["surface"]}'
    nx.draw_networkx_edge_labels(G, pos, edge_labels=labels, font_size=7, ax=ax)

    ax.set_title("道路ネットワークと選択経路")
    ax.axis("off")
    st.pyplot(fig)

with right:
    st.subheader(route_title)
    st.write(order_text)

    c1, c2 = st.columns(2)
    c1.metric("走行距離", f"{distance:.0f} m")
    c2.metric("総コスト", f"{total_cost:.1f}")

    c3, c4 = st.columns(2)
    c3.metric("砂利・悪路区間", f"{rough_distance:.0f} m")
    c4.metric("悪路割合", f"{(rough_distance / distance * 100 if distance else 0):.1f} %")

    st.divider()
    st.subheader("距離だけで選んだ場合との比較")

    compare = pd.DataFrame(
        {
            "指標": ["走行距離 [m]", "砂利・悪路区間 [m]", "悪路割合 [%]"],
            "距離だけ": [
                round(baseline_distance, 1),
                round(baseline_rough, 1),
                round(baseline_rough / baseline_distance * 100, 1),
            ],
            "悪路考慮": [
                round(distance, 1),
                round(rough_distance, 1),
                round(rough_distance / distance * 100, 1),
            ],
        }
    )
    st.dataframe(compare, hide_index=True, use_container_width=True)

st.divider()

st.subheader("このアプリで使っているグラフ理論")

st.markdown(
    r"""
- **頂点**：交差点・出発地・目的地・訪問地点
- **辺**：キックボードが通行できる道路
- **辺の重み**：距離と路面状態から計算した走行コスト
- **最短経路探索**：START→GOALモードでは、重み付きグラフ上のDijkstra法で経路を求める
- **巡回セールスマン問題（第3章）**：巡回モードでは、複数の指定地点をすべて訪れて出発地点に戻る順番を求める

使用する重みは次式です。

\[
w_{ij}=d_{ij}+\alpha \, r_{ij} P
\]

- \(d_{ij}\)：道路 \(i-j\) の距離
- \(r_{ij}\)：路面の悪さ（舗装0、軽い凹凸1、砂利2、悪路3）
- \(\alpha\)：悪路を避ける強さ
- \(P\)：路面の悪さを距離相当へ換算する値

このモデルでは、α=0なら距離だけを重視し、αを大きくすると多少遠回りしてでも悪路を避けます。
"""
)

with st.expander("道路データを見る"):
    show = roads.copy()
    show["roughness"] = show["surface"].map(surface_score)
    show["cost"] = (
        show["distance_m"]
        + alpha * show["roughness"] * penalty_scale
    )
    st.dataframe(show, hide_index=True, use_container_width=True)

st.info(
    "注意：このデータは課題用の架空データです。最終版では、実際に測定した距離や路面状態、"
    "ヨー角速度RMSなどを重みに反映すると研究とのつながりがより強くなります。"
)
