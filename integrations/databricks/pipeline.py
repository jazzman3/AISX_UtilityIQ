# Databricks notebook source
# Run in an authorized sandbox with PySpark, Delta Lake and MLflow installed.
# All records are synthetic. Use a dedicated catalog/schema and restricted service principal.
import os
from pyspark.sql import SparkSession, functions as F
import mlflow
spark=SparkSession.builder.appName('UtilityIQ synthetic lakehouse').getOrCreate()
base=os.environ['UTILITYIQ_DELTA_PATH'].rstrip('/')
# Deterministic sample telemetry; no real utility systems.
bronze=spark.range(3000).select(F.col('id').alias('event_id'),F.concat(F.lit('asset-'),(F.col('id')%30).cast('string')).alias('asset_id'),(F.lit(35)+(F.col('id')%75)).cast('double').alias('temperature'),(F.lit(.5)+(F.col('id')%110)/10).alias('vibration'),F.lit('synthetic').alias('provenance'))
bronze.write.format('delta').mode('overwrite').save(base+'/bronze')
silver=spark.read.format('delta').load(base+'/bronze').dropDuplicates(['event_id']).filter(F.col('temperature').between(20,110))
silver.write.format('delta').mode('overwrite').save(base+'/silver')
gold=silver.groupBy('asset_id').agg(F.avg('temperature').alias('mean_temperature'),F.max('vibration').alias('max_vibration'),F.count('*').alias('sample_count'))
gold.write.format('delta').mode('overwrite').save(base+'/gold')
with mlflow.start_run(run_name='utilityiq-synthetic-pipeline'):
    mlflow.log_param('provenance','synthetic');mlflow.log_metric('silver_rows',silver.count());mlflow.log_metric('gold_assets',gold.count())
