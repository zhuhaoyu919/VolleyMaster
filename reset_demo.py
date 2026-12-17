"""Rebuild the schema and replace VolleyMaster's synthetic demo records."""

from init_db import DATABASE_PATH, initialize_database
from seed_data import seed_database


def main():
    initialize_database(DATABASE_PATH)
    seed_database()
    print(
        "演示环境已重建。运行 python app.py 启动服务，然后访问首页、/teams、"
        "/scoreboard、/rotation、/rules 和 /history。"
    )
    print("以后可再次运行 python reset_demo.py 重置演示数据。")


if __name__ == "__main__":
    main()
