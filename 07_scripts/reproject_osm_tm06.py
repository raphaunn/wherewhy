# Execute in the QGIS Python Console editor with the project saved in 09_qgis/.
from pathlib import Path
from qgis.core import (QgsProject, QgsVectorLayer, QgsCoordinateReferenceSystem,
                       QgsCoordinateTransform, QgsVectorFileWriter)

project = QgsProject.instance()
project_file = project.fileName()
if not project_file or Path(project_file).parent.name != '09_qgis':
    raise RuntimeError('Save and open the project inside wherewhy/09_qgis/ first.')
root = Path(project_file).parent.parent
source = root / '02_data_processed' / 'ww_lisboa_osm.gpkg'
target = root / '02_data_processed' / 'ww_lisboa_osm_tm06.gpkg'
if not source.is_file():
    raise RuntimeError(f'Source not found: {source}')
if target.exists():
    raise RuntimeError(f'Target already exists: {target}. Inspect it or rename it before retrying.')

layers = {
    'osm_pois_points': 22508, 'osm_pois_polygons': 6522,
    'osm_transport_points': 3997, 'osm_transport_polygons': 96,
    'osm_traffic_points': 19812, 'osm_traffic_polygons': 4684,
    'osm_roads': 68758, 'osm_railways': 1308,
    'osm_buildings': 80637, 'osm_landuse': 7293, 'osm_water': 462,
}
crs = QgsCoordinateReferenceSystem('EPSG:3763')
ctx = project.transformContext()
for i, (name, expected) in enumerate(layers.items()):
    layer = QgsVectorLayer(f'{source}|layername={name}', name, 'ogr')
    if not layer.isValid() or not layer.crs().isValid():
        raise RuntimeError(f'Invalid input layer or CRS: {name}')
    if layer.featureCount() != expected:
        raise RuntimeError(f'Input count differs from audited version: {name}')
    opts = QgsVectorFileWriter.SaveVectorOptions()
    opts.driverName = 'GPKG'
    opts.layerName = name
    opts.fileEncoding = 'UTF-8'
    opts.ct = QgsCoordinateTransform(layer.crs(), crs, ctx)
    opts.actionOnExistingFile = (QgsVectorFileWriter.CreateOrOverwriteFile if i == 0
                                 else QgsVectorFileWriter.CreateOrOverwriteLayer)
    result = QgsVectorFileWriter.writeAsVectorFormatV3(layer, str(target), ctx, opts)
    if result[0] != QgsVectorFileWriter.NoError:
        raise RuntimeError(f'Export failed for {name}: {result}')
    check = QgsVectorLayer(f'{target}|layername={name}', name, 'ogr')
    if not check.isValid() or check.crs().authid() != 'EPSG:3763' or check.featureCount() != expected:
        raise RuntimeError(f'Output verification failed: {name}')
    if set(layer.fields().names()) != set(check.fields().names()):
        raise RuntimeError(f'Output fields differ: {name}')
    print(f'OK | {name} | {expected} features | {check.crs().authid()}')
    del check, layer
print(f'Completed: {target}. Original source unchanged.')
