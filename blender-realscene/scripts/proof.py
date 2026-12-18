"""Read an opened .blend in background. Record camera state and optionally render PNGs."""
import argparse
import json
import sys
from pathlib import Path
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector


def choose_scene(name):
    if name is None:
        return bpy.context.scene
    if name in bpy.data.scenes:
        return bpy.data.scenes[name]
    found = [s for s in bpy.data.scenes if s.name.startswith(name)]
    if len(found) != 1:
        raise ValueError("Use an exact scene name or a unique prefix: " + str(list(bpy.data.scenes.keys())))
    return found[0]


def device_for(scene, request):
    scene.cycles.device = "CPU"
    if request != "CPU":
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for backend in ["OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"]:
            if request not in ("AUTO", backend):
                continue
            try:
                prefs.compute_device_type = backend
                if hasattr(prefs, "refresh_devices"):
                    prefs.refresh_devices()
                else:
                    prefs.get_devices()
            except (TypeError, RuntimeError):
                continue
            if any(d.type == backend for d in prefs.devices):
                for d in prefs.devices:
                    d.use = d.type == backend
                scene.cycles.device = "GPU"
                return backend
        if request != "AUTO":
            raise RuntimeError("Requested Cycles backend unavailable: " + request)
    return "CPU"


def camera_record(s, ob):
    deps = bpy.context.evaluated_depsgraph_get()
    obj = ob.evaluated_get(deps)
    d = obj.data
    return dict(camera=ob.name, matrix=[list(r) for r in obj.matrix_world],
                kind=d.type, lens=d.lens, shift=[d.shift_x,d.shift_y],
                sensor=[d.sensor_fit,d.sensor_width,d.sensor_height],
                dof=[d.dof.use_dof,d.dof.focus_distance,d.dof.aperture_fstop,
                     getattr(d.dof.focus_object, "name", None)], ortho_scale=d.ortho_scale,
                frame=s.frame_current, exposure=s.view_settings.exposure,
                color=[s.view_settings.view_transform,s.view_settings.look,s.view_settings.gamma],
                gate=[s.render.resolution_x,s.render.resolution_y,
                      s.render.pixel_aspect_x,s.render.pixel_aspect_y])


def project(s, camera, spec):
    w, h = spec["size"]
    r = s.render
    ratio = (r.resolution_x*r.pixel_aspect_x)/(r.resolution_y*r.pixel_aspect_y)
    if camera.data.type != "PERSP" or abs(ratio*h/w-1) > .002:
        raise ValueError("Projection needs a perspective camera matching the reference aspect.")
    out = []
    cam = camera.evaluated_get(bpy.context.evaluated_depsgraph_get())
    for p in spec["points"]:
        if "z" not in p and abs(cam.matrix_world.to_quaternion().to_matrix()[2][2]) > .0001:
            raise ValueError("For a tilted camera provide the real z of each landmark.")
        z = p.get("z", cam.matrix_world.translation.z)
        q = world_to_camera_view(s,cam,Vector((p["x"],p["y"],z)))
        if q.z <= 0:
            raise ValueError("Behind camera: " + p["label"])
        err = dict(label=p["label"],du=round(q.x*w-p["u"],2))
        if "v" in p and "z" in p:
            err["dv"] = round((1-q.y)*h-p["v"],2)
        out.append(err)
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scene")
    parser.add_argument("--cameras",nargs="+")
    parser.add_argument("--frame",type=int)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--width",type=int,default=800)
    parser.add_argument("--samples",type=int,default=12)
    parser.add_argument("--mode",choices=["beauty","clay","check"],default="beauty")
    parser.add_argument("--anchors",type=Path)
    parser.add_argument("--device",choices=["AUTO","CPU","OPTIX","CUDA","METAL","HIP","ONEAPI"],default="AUTO")
    if "--" not in sys.argv:
        parser.error("Pass script arguments after '--', e.g.: blender -b project.blend -P proof.py -- --out proofs/001")
    a=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError("Use Blender -b on a saved file in a disposable process.")
    if a.samples<1 or a.width<16:
        raise ValueError("Expected positive samples and width >= 16.")
    scene = choose_scene(a.scene)
    if bpy.context.window is not None:
        bpy.context.window.scene = scene
    if a.frame is not None:
        scene.frame_set(a.frame)
    cams = [scene.objects[n] for n in a.cameras] if a.cameras else [scene.camera]
    if not all(c and c.type=="CAMERA" for c in cams):
        raise ValueError("Choose valid cameras in the selected scene.")
    anchors = json.loads(a.anchors.read_text(encoding="utf-8-sig")) if a.anchors else None
    a.out.mkdir(parents=True,exist_ok=False)
    r = scene.render
    data = dict(blend=bpy.data.filepath,blender=bpy.app.version_string,scene=scene.name,
                mode=a.mode,objects=len(scene.objects),views=[])
    if a.mode != "check":
        r.engine = "CYCLES"
        r.use_sequencer = r.use_border = r.use_persistent_data = False
        r.use_multiview = False
        r.resolution_percentage = max(1,min(100,round(a.width*100/r.resolution_x)))
        r.image_settings.file_format = "PNG"
        r.image_settings.color_mode = "RGB"
        r.image_settings.color_depth = "8"
        r.use_file_extension = True
        scene.cycles.samples = a.samples
        scene.cycles.adaptive_min_samples = min(3,a.samples)
        scene.cycles.use_denoising = True
        if hasattr(scene.cycles, "denoising_use_gpu"):
            scene.cycles.denoising_use_gpu = False
        data.update(backend=device_for(scene,a.device),samples=a.samples,scale=r.resolution_percentage)
        # Keep grading in beauty mode, but never write additional compositing outputs.
        # Newer Blender stores compositor effects as standalone node groups.
        trees = list(bpy.data.node_groups)
        for s in bpy.data.scenes:
            if not hasattr(s,"compositor_effects"):
                tree = getattr(s,"compositing_node_group",None) or getattr(s,"node_tree",None)
                if tree:
                    trees.append(tree)
        for tree in trees:
            for node in tree.nodes:
                if node.type == "OUTPUT_FILE":
                    node.mute = True
        if a.mode == "clay":
            r.use_compositing=False
            material=bpy.data.materials.new("Inspection grey")
            material.diffuse_color=(.45,.45,.45,1)
            material.roughness=.8
            for layer in scene.view_layers:
                layer.material_override=material
    for i, cam in enumerate(cams,1):
        scene.camera = cam
        if bpy.context.scene == scene and bpy.context.view_layer is not None:
            bpy.context.view_layer.update()
        elif scene.view_layers:
            scene.view_layers[0].update()
        rec=camera_record(scene,cam)
        if anchors and i==1:
            rec["error_px"]=project(scene,cam,anchors)
        if a.mode!="check":
            image = a.out.resolve()/f"{i:02d}.png"
            r.filepath=str(image)
            result=bpy.ops.render.render(write_still=True,scene=scene.name)
            if "FINISHED" not in result or not image.is_file() or image.stat().st_size<32:
                raise RuntimeError("Missing proof: "+str(image))
            rec["file"]=image.name
        data["views"].append(rec)
    (a.out/"proof.json").write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")
    print("Proof record:",a.out.resolve()/"proof.json",flush=True)


if __name__=="__main__":
    main()
