"""Optional independent 3MF Consortium writer and strict read-back."""
import importlib


def load():
    try:
        library = importlib.import_module("lib3mf")
        wrapper = library.get_wrapper()
        version = tuple(wrapper.GetLibraryVersion())
    except (ImportError, OSError, AttributeError, RuntimeError) as exc:
        raise ValueError("lib3mf unavailable; install the optional pinned requirements or select --backend core") from exc
    if version != (2, 5, 0):
        raise ValueError("unsupported lib3mf version; use the pinned 2.5.0 dependency")
    return library, wrapper, version


def write(placed, target):
    library, wrapper, version = load()
    try:
        model = wrapper.CreateModel()
        # The library's default model unit is millimetre; the independent
        # inspection step rejects any other unit before publishing.
        for item, translation in placed:
            obj = model.AddMeshObject()
            obj.SetName(item["name"])
            for vertex in item["vertices"]:
                position = library.Position()
                for axis, coordinate in enumerate(vertex):
                    position.Coordinates[axis] = coordinate
                obj.AddVertex(position)
            for face in item["faces"]:
                triangle = library.Triangle()
                for axis, index in enumerate(face):
                    triangle.Indices[axis] = index
                obj.AddTriangle(triangle)
            model.AddBuildItem(obj, wrapper.GetTranslationTransform(*translation))
        writer = model.QueryWriter("3mf")
        writer.SetStrictModeActive(True)
        writer.WriteToFile(str(target))
        if writer.GetWarningCount():
            raise ValueError("lib3mf writer reported warnings")
        # Re-read with a new native model, then the caller checks ZIP/XML,
        # exact object identities and placement independently.
        check = wrapper.CreateModel()
        reader = check.QueryReader("3mf")
        reader.SetStrictModeActive(True)
        reader.ReadFromFile(str(target))
        if reader.GetWarningCount():
            raise ValueError("lib3mf reader reported warnings")
        iterator = check.GetBuildItems()
        count = 0
        while iterator.MoveNext():
            count += 1
        if count != len(placed):
            raise ValueError("lib3mf read-back build count differs")
    except Exception as exc:
        raise ValueError(f"lib3mf generation or strict read-back failed: {exc}") from exc
    return ".".join(map(str, version))
