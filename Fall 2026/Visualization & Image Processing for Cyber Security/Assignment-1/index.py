import math
import vtk

# loading the globe
globe_reader = vtk.vtkOBJReader()
globe_reader.SetFileName("globe/globe.obj")
globe_reader.Update()
globe = globe_reader.GetOutput()

if globe.GetNumberOfPoints() == 0:
    raise RuntimeError("Could not load globe/globe.obj")
bounds = globe.GetBounds()
center = (
    (bounds[0] + bounds[1]) / 2,
    (bounds[2] + bounds[3]) / 2,
    (bounds[4] + bounds[5]) / 2,
)
radius = max(
    bounds[1] - bounds[0],
    bounds[3] - bounds[2],
    bounds[5] - bounds[4],
) / 2

globe_mapper = vtk.vtkPolyDataMapper()
globe_mapper.SetInputConnection(globe_reader.GetOutputPort())
globe_actor = vtk.vtkActor()
globe_actor.SetMapper(globe_mapper)
globe_actor.GetProperty().SetColor(0.2, 0.4, 0.7)
globe_actor.GetProperty().SetOpacity(0.85)

# readd the locations and weights
points = vtk.vtkPoints()
weights = vtk.vtkFloatArray()
weights.SetName("weight")
marker_scales = vtk.vtkFloatArray()
marker_scales.SetName("marker_scale")
min_weight = 1
max_weight = 500

with open("locations.dat", "r") as file:
    for line in file:
        values = line.split()
        if len(values) < 3:
            continue
        try:
            longitude = float(values[0])
            latitude = float(values[1])
            weight = float(values[2])
        except ValueError:
            continue
        # validate geographic coordinates first
        if not (-180 <= longitude <= 180):
            continue
        if not (-90 <= latitude <= 90):
            continue
        # and converting degrees to radians
        lon = math.radians(longitude)
        lat = math.radians(latitude)
        # now converting geographic coordinates to 3D
        x = radius * math.cos(lat) * math.cos(lon)
        y = radius * math.cos(lat) * math.sin(lon)
        z = radius * math.sin(lat)
        # raise the points slightly above globe surface for visual appropriation
        scale = 1.01
        x = center[0] + x * scale
        y = center[1] + y * scale
        z = center[2] + z * scale
        points.InsertNextPoint(x, y, z)
        weights.InsertNextValue(weight)
        # map weight 1-500 to marker size 0.5-3.0 (our locations.dat is manually created one :D)
        marker_scale = 0.5 + (
            (weight - min_weight)
            / (max_weight - min_weight)
        ) * 2.5
        marker_scales.InsertNextValue(marker_scale)
print("Total locations:", points.GetNumberOfPoints())

# create weight scaled markers
point_data = vtk.vtkPolyData()
point_data.SetPoints(points)
point_data.GetPointData().AddArray(weights)
point_data.GetPointData().SetScalars(marker_scales)
sphere = vtk.vtkSphereSource()
sphere.SetRadius(radius * 0.008)
sphere.SetThetaResolution(8)
sphere.SetPhiResolution(8)
glyph = vtk.vtkGlyph3D()
glyph.SetInputData(point_data)
glyph.SetSourceConnection(sphere.GetOutputPort())
glyph.SetScaleModeToScaleByScalar()
glyph.SetScaleFactor(1.0)
glyph.Update()
marker_mapper = vtk.vtkPolyDataMapper()
marker_mapper.SetInputConnection(glyph.GetOutputPort())
marker_actor = vtk.vtkActor()
marker_actor.SetMapper(marker_mapper)
marker_actor.GetProperty().SetColor(1.0, 0.1, 0.1)

# render the globe and the markers
renderer = vtk.vtkRenderer()
renderer.SetBackground(0.05, 0.05, 0.12)
renderer.AddActor(globe_actor)
renderer.AddActor(marker_actor)
window = vtk.vtkRenderWindow()
window.AddRenderer(renderer)
window.SetSize(1000, 800)
window.SetWindowName("Weighted IP Locations")
interactor = vtk.vtkRenderWindowInteractor()
interactor.SetRenderWindow(window)
renderer.ResetCamera()
window.Render()
interactor.Start()
