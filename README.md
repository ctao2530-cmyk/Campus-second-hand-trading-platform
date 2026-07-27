# 校园二手系统交易网站

本项目是一个基于 `Django + SQLite + Django Templates + Bootstrap 5` 开发的校园二手交易平台，面向大学校园内部学生使用，支持商品发布、商品浏览、搜索筛选、收藏、私信咨询、好友管理、交易记录和后台管理。

项目文档请查看：

- [源码售卖介绍文档.md](E:\codex-project\客户项目\校园二手系统交易网站\源码售卖介绍文档.md)
- [功能清单.md](E:\codex-project\客户项目\校园二手系统交易网站\功能清单.md)
- [项目部署说明.md](E:\codex-project\客户项目\校园二手系统交易网站\项目部署说明.md)

## 快速启动

```bash
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

访问地址：

- 前台首页：[http://127.0.0.1:8000/](http://127.0.0.1:8000/)
- 后台管理：[http://127.0.0.1:8000/admin/](http://127.0.0.1:8000/admin/)

## 环境依赖

- Python 3.11 及以上
- Django 5.0.1
- Pillow 11.1.0

## 当前项目结构

- [campus_market](E:\codex-project\客户项目\校园二手系统交易网站\campus_market)
- [market](E:\codex-project\客户项目\校园二手系统交易网站\market)
- [templates](E:\codex-project\客户项目\校园二手系统交易网站\templates)
- [static](E:\codex-project\客户项目\校园二手系统交易网站\static)
- [media](E:\codex-project\客户项目\校园二手系统交易网站\media)
- [db.sqlite3](E:\codex-project\客户项目\校园二手系统交易网站\db.sqlite3)
