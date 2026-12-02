# PyMySQL is a pure-python MySQL driver. It is installed as "MySQLdb" so Django can use it
# without needing C build tools (handy on Windows). Skipped when running on SQLite.
try:
    import pymysql

    pymysql.install_as_MySQLdb()
except ImportError:  # pragma: no cover
    pass
