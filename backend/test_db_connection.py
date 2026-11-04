from sqlalchemy import create_engine, text

engine = create_engine('postgresql+psycopg://clinicflow:clinicflow@localhost:5433/clinicflow')
with engine.connect() as conn:
    result = conn.execute(text('SELECT version()'))
    print(result.scalar())
