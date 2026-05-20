import psycopg2
try:
    conn = psycopg2.connect(dbname='hr_collex_db', user='postgres', password='12345678', host='localhost')
    print('DATABASE_EXISTS')
    conn.close()
except psycopg2.OperationalError as e:
    if "does not exist" in str(e):
        print('DATABASE_NOT_FOUND')
    elif "authentication failed" in str(e):
        print('AUTH_FAILED')
    else:
        print(f'ERROR: {e}')
