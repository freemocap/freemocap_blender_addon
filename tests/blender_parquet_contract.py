"""Small adversarial recording fixtures; no producer package is imported."""
from copy import deepcopy
import importlib
import json

import bpy
import numpy as np


def run(package, output):
    dependencies = importlib.import_module(package + '.utilities.dependencies')
    arrow, parquet = dependencies.require_module('pyarrow'), dependencies.parquet_module()
    reader = importlib.import_module(package + '.freemocap_data_handler.parquet_recording')
    loader = importlib.import_module(package + '.core_functions.parquet_import')
    api = importlib.import_module(package + '.export_api')
    identity = dict(source='model:standard_human', sensor_group='test', reference_frame='world')
    model = dict(skeleton=dict(coordinate_system='blender',
        landmarks=[dict(name=n, segment=s, position=[0, .1, 0]) for n, s in [('a', 'root'), ('b', 'child')]],
        segments=[dict(name=s, landmarks=[n], frame=dict(primary_axis=[1, 1])) for n, s in [('a', 'root'), ('b', 'child')]]),
        rest_pose=dict(parents=dict(root=None, child='root')))
    channels = [dict(identity, kind=k, names=['a', 'b'] if k == 'LANDMARKS_3D' else ['root', 'child'],
                     components=dict.fromkeys('wxyz' if k == 'ROTATIONS_WORLD' else 'xyz', '1' if k == 'ROTATIONS_WORLD' else 'mm'))
                for k in ('LANDMARKS_3D', 'SEGMENT_ORIGINS', 'ROTATIONS_WORLD')]
    color_identity = dict(source='keypoint_model:test', sensor_group='test', reference_frame='world')
    color_names = ['color_markers.red', 'color_markers.green']
    channels.append(dict(color_identity, kind='COLOR_MARKERS_3D', names=color_names,
                         components=dict.fromkeys(('x', 'y', 'z'), 'mm')))
    run = dict(channels=channels, reference_frames=dict(world=dict(basis='blender_x_right_y_forward_z_up')),
               sources={'keypoint_model:test': dict(kind='tracker', definition=dict(color_markers=[
                   dict(name='red', target_color_rgb=[255, 0, 0]),
                   dict(name='green', target_color_rgb=[0, 255, 0])]))},
               models=dict(standard_human=model), scale_fits=[dict(identity, units='mm', fit=dict(segment_scales=dict(root=1000., child=1000.)))])
    descriptor = dict(schema_version=1, selected_run_id=4, runs={'4': run})
    rows = []
    for channel in channels:
        for frame in range(7, 10):
            for name in channel['names']:
                for component in channel['components']:
                    rotation = dict(zip('wxyz', [2 ** -.5, 0., 0., 2 ** -.5]))
                    value = rotation[component] if channel['kind'] == 'ROTATIONS_WORLD' else dict(x=1000., y=frame * 100., z=3000.)[component]
                    if frame == 9 and name in ('a', 'root'):
                        value = None
                    rows.append(dict(identity, channel=channel['kind'], frame_number=frame, timestamp_s=frame / 30.,
                                     name=name, component=component, value=value, units=channel['components'][component], run_id=4))
    for frame in range(7, 10):
        for name in color_names:
            for component, value in zip(('x', 'y', 'z'), (100., frame * 100., 200.)):
                rows.append(dict(color_identity, channel='COLOR_MARKERS_3D', frame_number=frame,
                                 timestamp_s=frame / 30., name=name, component=component,
                                 value=value, units='mm', run_id=4))
    path = output / 'contract_data.parquet'
    def write(meta=descriptor, values=rows):
        # Reverse rows to ensure import depends on keys, not physical ordering.
        table = arrow.Table.from_pylist(list(reversed(values)))
        parquet.write_table(table.replace_schema_metadata({b'freemocap.recording': json.dumps(meta).encode()}), path)
    write()
    data = reader.read_recording(path)
    np.testing.assert_allclose(data['channels']['LANDMARKS_3D']['b'][0], [1., .7, 3.])
    color_data = reader.read_color_markers(path)
    assert color_data is not None
    assert set(color_data['markers']) == {'red', 'green'}
    np.testing.assert_allclose(color_data['markers']['red'][0], [.1, .7, .2])
    assert color_data['colors']['red'] == (255, 0, 0)
    failures = []
    def rejects(label, meta=descriptor, values=rows, **kwargs):
        write(meta, values)
        try:
            reader.read_recording(path, **kwargs)
        except ValueError:
            failures.append(label)
        else:
            raise AssertionError('Accepted invalid contract: ' + label)
    rejects('unknown run', run_id=99)
    rejects('duplicate component', values=rows + [rows[0]])
    rejects('missing component', values=rows[1:])
    broken = deepcopy(descriptor)
    broken['schema_version'] = 999
    rejects('unknown schema', meta=broken)
    broken = deepcopy(descriptor)
    broken['runs']['4']['channels'][0]['components']['x'] = 'm'
    rejects('wrong units', meta=broken)
    broken = deepcopy(descriptor)
    broken['runs']['4']['reference_frames']['world']['basis'] = 'unknown'
    rejects('wrong basis', meta=broken)
    broken = deepcopy(descriptor)
    broken['runs']['4']['channels'].append(dict(channels[0], sensor_group='another'))
    rejects('ambiguous sensor group', meta=broken)
    write(broken)
    reader.read_recording(path, sensor_group='test')
    bad_rows = deepcopy(rows)
    next(r for r in bad_rows if r['channel'] == 'ROTATIONS_WORLD' and r['component'] == 'w')['value'] = 5.
    rejects('nonunit quaternion', values=bad_rows)
    bad_rows = deepcopy(rows)
    bad_rows[0]['timestamp_s'] += .001
    rejects('conflicting timestamp', values=bad_rows)
    # A fitted-skeleton source must never override the canonical model result.
    wrong_source = [dict(r, source='skeleton_fit:standard_human', value=999.) for r in rows]
    write(values=rows + wrong_source)
    scene = loader.load_parquet(path)
    bpy.context.scene.frame_set(9)
    assert not scene['segments']['child'].hide_viewport
    assert scene['segments']['root'].hide_viewport
    assert scene['rig'].pose.bones['child']['sample_valid']
    assert not scene['rig'].pose.bones['root']['sample_valid']
    assert set(scene['color_markers']) == {'red', 'green'}
    assert bpy.data.objects['red_sphere'].parent == bpy.data.objects['red']
    np.testing.assert_allclose(bpy.data.materials['red_color_marker_material'].diffuse_color[:3], (1., 0., 0.))
    # Exercise the real public export API, then reload its actual saved result.
    blend_folder = output / 'custom-blend-destination'
    blend_folder.mkdir(exist_ok=True)
    blend = blend_folder / 'contract-export.blend'
    api.export_recording(recording_path=path, blend_file_path=blend, route='parquet_segments',
                         config={'export_3d_model': {'formats': ['bvh']}})
    model_folder = path.parent / 'exports' / '3d_models'
    assert list(model_folder.glob('*.bvh'))
    assert list(model_folder.glob('*.bvh.metadata.json'))
    assert not (blend_folder / '3d_models').exists()
    assert not (blend_folder / 'exports').exists()
    bpy.ops.wm.open_mainfile(filepath=str(blend))
    bpy.context.scene.frame_set(7)
    imported = [o for o in bpy.data.objects if o.get('import_route') == 'parquet_segments']
    assert len(imported) == 2
    assert all(o['run_id'] == 4 for o in imported)
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    return dict(rejected=failures, explicit_sensor_selection=True, source_isolation=True,
                missing_parent_keeps_child=True, real_export_api=True)
