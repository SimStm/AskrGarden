// Development tool, not part of the package: writes engine/unity/Shaders/Graph/*.shadergraph with Shader Graph's own
// (internal) data model, so the files are exactly what the editor would save. Run it with
//   .venv/Scripts/python scripts/unity_shader_check.py --method AskrGraphGen.Run
// which copies this folder into the check project and adds HDRP to it. The assembly carries the name of one of the
// assemblies Shader Graph, URP and HDRP declare as friends (InternalsVisibleTo): that is how this code reaches their
// internal types without reflection. Never ship it.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Text;
using UnityEditor;
using UnityEditor.Rendering.HighDefinition.ShaderGraph;
using UnityEditor.Rendering.Universal.ShaderGraph;
using UnityEditor.Graphing;
using UnityEditor.ShaderGraph;
using UnityEditor.ShaderGraph.Drawing;
using UnityEditor.ShaderGraph.Internal;
using UnityEngine;

public static class AskrGraphGen
{
    const string Report = "askr_check.txt";
    const string Dir = "Packages/br.dev.sims.askrgarden.forest/Shaders/Graph";
    const string Shaders = "Packages/br.dev.sims.askrgarden.forest/Shaders/";

    public static void Run()
    {
        var sb = new StringBuilder();
        int errors = 0;
        try
        {
            string vegetation = Dir + "/Vegetation.shadergraph";
            string impostor = Dir + "/Impostor.shadergraph";
            Write(vegetation, Vegetation());
            Write(impostor, Impostor());
            AssetDatabase.Refresh();
            foreach (string path in new[] { vegetation, impostor })
            {
                AssetDatabase.ImportAsset(path, ImportAssetOptions.ForceUpdate);
                var shader = AssetDatabase.LoadAssetAtPath<Shader>(path);
                if (shader == null)
                {
                    errors++;
                    sb.AppendLine("ERROR " + path + ": no shader after import");
                    continue;
                }
                sb.AppendLine(path + " -> \"" + shader.name + "\", " + shader.subshaderCount + " subshaders, "
                    + shader.GetPropertyCount() + " properties");
                foreach (var m in ShaderUtil.GetShaderMessages(shader))
                {
                    if (m.severity == UnityEditor.Rendering.ShaderCompilerMessageSeverity.Error) errors++;
                    sb.AppendLine("  " + m.severity + ": " + m.message + " (" + m.file + ":" + m.line + ")");
                }
            }
        }
        catch (Exception e)
        {
            errors++;
            sb.AppendLine("EXCEPTION " + e);
        }
        sb.AppendLine(errors == 0 ? "OK" : errors + " error(s)");
        File.WriteAllText(Report, sb.ToString());
        EditorApplication.Exit(errors == 0 ? 0 : 3);
    }

    // Also leaves the generated shader text in the check project (askr_graph_<name>.shader), to read when a pass
    // does not compile.
    static void Write(string path, GraphData graph)
    {
        FileUtilities.WriteShaderGraphToDisk(path, graph);
        string name = Path.GetFileNameWithoutExtension(path);
        var generator = new Generator(graph, null, GenerationMode.ForReals, name, humanReadable: true);
        File.WriteAllText("askr_graph_" + name + ".shader", generator.generatedShader);
    }

    // ---- graphs -----------------------------------------------------------------------------------------------------

    static GraphData Vegetation()
    {
        GraphData g = NewGraph(false, new[]
        {
            BlockFields.VertexDescription.Position, BlockFields.VertexDescription.Normal, BlockFields.VertexDescription.Tangent,
            BlockFields.SurfaceDescription.BaseColor, BlockFields.SurfaceDescription.NormalTS,
            BlockFields.SurfaceDescription.Metallic, BlockFields.SurfaceDescription.Smoothness,
            BlockFields.SurfaceDescription.Emission, BlockFields.SurfaceDescription.Occlusion,
            BlockFields.SurfaceDescription.Alpha, BlockFields.SurfaceDescription.AlphaClipThreshold,
        });

        Texture(g, "_BaseMap", "Base Color (RGB) Opacity (A)", Texture2DShaderProperty.DefaultType.White);
        Colour(g, "_BaseColor", "Color", Color.white);
        Float(g, "_Cutoff", "Alpha Cutoff", 0.5f, 0f, 1f);
        Toggle(g, "_NormalMap", "Use Normal Map", false);
        Texture(g, "_BumpMap", "Normal Map", Texture2DShaderProperty.DefaultType.NormalMap);
        Float(g, "_BumpScale", "Normal Strength", 1f, 0f, 2f);
        Toggle(g, "_OrmMapOn", "Use Occlusion Roughness Metallic Map", false);
        Texture(g, "_OrmMap", "Occlusion (R) Roughness (G) Metallic (B)", Texture2DShaderProperty.DefaultType.White);
        Float(g, "_Smoothness", "Smoothness", 0.2f, 0f, 1f);
        Float(g, "_Metallic", "Metallic", 0f, 0f, 1f);
        Float(g, "_OcclusionStrength", "Occlusion Strength", 1f, 0f, 1f);
        Float(g, "_VertexOcclusion", "Crown Occlusion (vertex)", 1f, 0f, 1f);
        Float(g, "_LeafReflection", "Surroundings Mirrored By Leaves", 0.25f, 0f, 1f);
        Colour(g, "_HueVariation", "Color Variation (RGB) Amount (A)", new Color(1f, 0.6f, 0.2f, 0f));
        Toggle(g, "_Wind", "Wind", true);
        Float(g, "_SwayAmp", "Trunk Sway (degrees)", 3f, 0f, 30f);
        Float(g, "_SwayFreq", "Trunk Sway Frequency (Hz)", 0.25f, 0.02f, 3f);
        Float(g, "_BranchAmp", "Branch Bend (degrees)", 12f, 0f, 60f);
        Float(g, "_BranchFreq", "Branch Frequency (Hz)", 0.6f, 0.02f, 5f);
        Float(g, "_BranchIndependence", "Branch Independence", 0.35f, 0f, 1f);
        Float(g, "_FadeOut", "Dissolve Before This Distance (m, 0 = off)", 0f);
        Float(g, "_FlutterAmp", "Leaf Flutter (m)", 0.03f, 0f, 0.3f);
        Float(g, "_FlutterFreq", "Leaf Flutter Frequency (Hz)", 2.5f, 0.1f, 12f);
        Float(g, "_LeafTwist", "Leaf Swing (m)", 0f, 0f, 0.3f);
        Float(g, "_TreeHeight", "Tree Height (m)", 10f);
        Float(g, "_WindDefaultStrength", "Strength Without An AskrWind Component", 0.3f, 0f, 1f);
        Float(g, "_WindFadeStart", "Fade Start Without A Component (m)", 60f);
        Float(g, "_WindFadeEnd", "Fade End Without A Component (m)", 120f);
        Vector(g, "_AxisSign", "Tree To Object Axis Sign", new Vector4(-1f, 1f, 1f, 0f));
        Vector(g, "_AskrFade", "Distance Fade (set by AskrForest)", Vector4.zero);
        Vector(g, "_AskrFadeColor", "Debug Color (set by AskrForest)", Vector4.zero);

        // Vertex stage.
        var position = Place(g, Space(new PositionNode(), CoordinateSpace.Object), -900, -100);
        var normal = Place(g, Space(new NormalVectorNode(), CoordinateSpace.Object), -900, 60);
        var uv1 = Place(g, new UVNode { uvChannel = UVChannel.UV1 }, -900, 220);
        var uv2 = Place(g, new UVNode { uvChannel = UVChannel.UV2 }, -900, 380);
        var colour = Place(g, new VertexColorNode(), -900, 540);
        var time = Place(g, new TimeNode(), -900, 700);
        var vertex = Function(g, "AskrVegetationGraph.hlsl", "AskrVegetationVertex", -500, 100,
            new[] { In3("PositionOS"), In3("NormalOS"), In4("PivotXY"), In4("PivotZLevel"), In4("Color"), In1("Time") },
            new[] { Out3("OutPosition"), Out3("OutNormal") });
        Wire(g, position, 0, vertex, "PositionOS");
        Wire(g, normal, 0, vertex, "NormalOS");
        Wire(g, uv1, 0, vertex, "PivotXY");
        Wire(g, uv2, 0, vertex, "PivotZLevel");
        Wire(g, colour, 0, vertex, "Color");
        Wire(g, time, 0, vertex, "Time");
        ToBlock(g, vertex, "OutPosition", BlockFields.VertexDescription.Position);
        ToBlock(g, vertex, "OutNormal", BlockFields.VertexDescription.Normal);

        // Fragment stage.
        var uv0 = Place(g, new UVNode { uvChannel = UVChannel.UV0 }, -900, 900);
        var colourF = Place(g, new VertexColorNode(), -900, 1060);
        var positionF = Place(g, Space(new PositionNode(), CoordinateSpace.World), -900, 1220);
        var normalF = Place(g, Space(new NormalVectorNode(), CoordinateSpace.World), -900, 1380);
        var tangentF = Place(g, Space(new TangentVectorNode(), CoordinateSpace.World), -900, 1540);
        var bitangentF = Place(g, Space(new BitangentVectorNode(), CoordinateSpace.World), -900, 1700);
        var viewF = Place(g, Space(new ViewDirectionNode(), CoordinateSpace.World), -900, 1860);
        var surface = Function(g, "AskrVegetationGraph.hlsl", "AskrVegetationSurface", -500, 1000,
            new[] { In4("UV"), In4("Color"), In3("PositionWS"), In3("NormalWS"), In3("TangentWS"), In3("BitangentWS"), In3("ViewWS"), In4("Pixel") },
            new[]
            {
                Out3("BaseColor"), Out1("Alpha"), Out1("AlphaClipThreshold"), Out3("NormalTS"), Out1("Metallic"),
                Out1("Smoothness"), Out1("Occlusion"),
            });
        Wire(g, uv0, 0, surface, "UV");
        Wire(g, colourF, 0, surface, "Color");
        Wire(g, positionF, 0, surface, "PositionWS");
        Wire(g, normalF, 0, surface, "NormalWS");
        Wire(g, tangentF, 0, surface, "TangentWS");
        Wire(g, bitangentF, 0, surface, "BitangentWS");
        Wire(g, viewF, 0, surface, "ViewWS");
        Wire(g, Place(g, PixelPosition(), -900, 2020), 0, surface, "Pixel");
        ToBlock(g, surface, "BaseColor", BlockFields.SurfaceDescription.BaseColor);
        ToBlock(g, surface, "Alpha", BlockFields.SurfaceDescription.Alpha);
        ToBlock(g, surface, "AlphaClipThreshold", BlockFields.SurfaceDescription.AlphaClipThreshold);
        ToBlock(g, surface, "NormalTS", BlockFields.SurfaceDescription.NormalTS);
        ToBlock(g, surface, "Metallic", BlockFields.SurfaceDescription.Metallic);
        ToBlock(g, surface, "Smoothness", BlockFields.SurfaceDescription.Smoothness);
        ToBlock(g, surface, "Occlusion", BlockFields.SurfaceDescription.Occlusion);
        g.ValidateGraph();
        return g;
    }

    static GraphData Impostor()
    {
        GraphData g = NewGraph(true, new[]
        {
            BlockFields.VertexDescription.Position, BlockFields.VertexDescription.Normal, BlockFields.VertexDescription.Tangent,
            BlockFields.SurfaceDescription.BaseColor, BlockFields.SurfaceDescription.NormalOS,
            BlockFields.SurfaceDescription.Metallic, BlockFields.SurfaceDescription.Smoothness,
            BlockFields.SurfaceDescription.Emission, BlockFields.SurfaceDescription.Occlusion,
            BlockFields.SurfaceDescription.Alpha, BlockFields.SurfaceDescription.AlphaClipThreshold,
        });

        Texture(g, "_BaseMap", "Base Color Atlas (RGB) Coverage (A)", Texture2DShaderProperty.DefaultType.White);
        Texture(g, "_NormalDepthMap", "Normal (RGB) Depth (A) Atlas", Texture2DShaderProperty.DefaultType.Grey);
        Texture(g, "_StripsMap", "Strip Bounds", Texture2DShaderProperty.DefaultType.Grey);
        Colour(g, "_BaseColor", "Tint", Color.white);
        Float(g, "_Cutoff", "Alpha Cutoff", 0.5f, 0f, 1f);
        Float(g, "_Smoothness", "Smoothness", 0.4f, 0f, 1f);
        Float(g, "_SunShade", "Shade Between Leaves (darker, like the crown made of leaves)", 0.37f, 0f, 1f);
        Float(g, "_CrownShadow", "Shade Of The Crown On Itself", 2.2f, 0f, 12f);
        Float(g, "_AtlasSharpness", "Sharpness Of Small Copies", 0.7f, 0f, 1.5f);
        Enum(g, "_AskrQuality", "Quality (High = 3 frames + parallax, Medium = 3 frames, Low = 1 frame)", 0,
            new[] { "High", "Medium", "Low" }, new[] { 0, 1, 2 });
        Enum(g, "_Strips", "Strips Drawn", 8, new[] { "Eight", "Four", "Two", "One" }, new[] { 8, 4, 2, 1 });
        Float(g, "_StripMargin", "Strip Margin", 0.03125f, 0f, 0.25f);
        Vector(g, "_Centre", "Centre (tree space)", Vector4.zero);
        Float(g, "_Radius", "Radius", 1f);
        Float(g, "_CrownRadius", "Crown Radius (0 = half the radius)", 0f);
        Float(g, "_Grid", "Grid", 8f);
        Float(g, "_AtlasMaxMip", "Safe Atlas Mip", 0f);
        Float(g, "_FramePx", "Frame Size (px)", 256f);
        Toggle(g, "_Hemi", "Hemisphere Layout", true);
        Float(g, "_MeshStrips", "Strips In The Card Mesh", 8f);
        Vector(g, "_AxisSign", "Tree To Object Axis Sign", new Vector4(-1f, 1f, 1f, 0f));
        Vector(g, "_AskrFade", "Distance Fade (set by AskrForest)", Vector4.zero);
        Vector(g, "_AskrFadeColor", "Debug Color (set by AskrForest)", Vector4.zero);

        var position = Place(g, Space(new PositionNode(), CoordinateSpace.Object), -900, -100);
        var uv0 = Place(g, new UVNode { uvChannel = UVChannel.UV0 }, -900, 60);
        var vertex = Function(g, "AskrImpostorGraph.hlsl", "AskrImpostorVertex", -500, 0,
            new[] { In3("PositionOS"), In4("UV") },
            new[] { Out3("OutPosition"), Out3("OutNormal"), Out3("OutTangent") });
        Wire(g, position, 0, vertex, "PositionOS");
        Wire(g, uv0, 0, vertex, "UV");
        ToBlock(g, vertex, "OutPosition", BlockFields.VertexDescription.Position);
        ToBlock(g, vertex, "OutNormal", BlockFields.VertexDescription.Normal);
        ToBlock(g, vertex, "OutTangent", BlockFields.VertexDescription.Tangent);

        var positionF = Place(g, Space(new PositionNode(), CoordinateSpace.Object), -900, 500);
        var surface = Function(g, "AskrImpostorGraph.hlsl", "AskrImpostorSurface", -500, 500,
            new[] { In3("PositionOS"), In3("LightWS"), In4("Pixel") },
            new[]
            {
                Out3("BaseColor"), Out1("Alpha"), Out1("AlphaClipThreshold"), Out3("NormalOS"), Out1("Smoothness"), Out1("Occlusion"),
            });
        Wire(g, positionF, 0, surface, "PositionOS");
        Wire(g, Place(g, new MainLightDirectionNode(), -900, 660), 0, surface, "LightWS");
        Wire(g, Place(g, PixelPosition(), -900, 820), 0, surface, "Pixel");
        ToBlock(g, surface, "BaseColor", BlockFields.SurfaceDescription.BaseColor);
        ToBlock(g, surface, "Alpha", BlockFields.SurfaceDescription.Alpha);
        ToBlock(g, surface, "AlphaClipThreshold", BlockFields.SurfaceDescription.AlphaClipThreshold);
        ToBlock(g, surface, "NormalOS", BlockFields.SurfaceDescription.NormalOS);
        ToBlock(g, surface, "Smoothness", BlockFields.SurfaceDescription.Smoothness);
        ToBlock(g, surface, "Occlusion", BlockFields.SurfaceDescription.Occlusion);
        g.ValidateGraph();
        return g;
    }

    // ---- targets ----------------------------------------------------------------------------------------------------

    static GraphData NewGraph(bool impostor, BlockFieldDescriptor[] blocks)
    {
        var g = new GraphData();
        g.AddContexts();

        var urp = new UniversalTarget();
        urp.TrySetActiveSubTarget(typeof(UniversalLitSubTarget));
        urp.alphaClip = true;
        urp.supportsLodCrossFade = true;
        urp.renderFace = impostor ? RenderFace.Front : RenderFace.Both;
        urp.allowMaterialOverride = !impostor; // vegetation: Render Face and Alpha Clipping per material (bark, leaves)
        ((UniversalLitSubTarget)urp.activeSubTarget).normalDropOffSpace =
            impostor ? NormalDropOffSpace.Object : NormalDropOffSpace.Tangent;

        var hd = new HDTarget();
        hd.TrySetActiveSubTarget(typeof(HDLitSubTarget));
        var lit = (HDLitSubTarget)hd.activeSubTarget;
        lit.systemData.alphaTest = true;
        lit.systemData.doubleSidedMode = impostor ? DoubleSidedMode.Disabled : DoubleSidedMode.Enabled;
        lit.builtinData.supportLodCrossFade = true;
        lit.lightingData.normalDropOffSpace = impostor ? NormalDropOffSpace.Object : NormalDropOffSpace.Tangent;

        g.InitializeOutputs(new Target[] { urp, hd }, blocks);
        g.AddCategory(CategoryData.DefaultCategory());
        g.path = "AskrGarden/Graph";
        return g;
    }

    // ---- properties -------------------------------------------------------------------------------------------------

    static void Add(GraphData g, AbstractShaderProperty p, string reference, string display)
    {
        p.displayName = display;
        p.overrideReferenceName = reference;
        g.AddGraphInput(p);
        if (p.referenceName != reference)
            throw new InvalidOperationException("property " + reference + " became " + p.referenceName);
        g.InsertItemIntoCategory(g.categories.First().categoryGuid, p);
    }

    static void Float(GraphData g, string reference, string display, float value, float min = 0f, float max = 0f)
    {
        var p = new Vector1ShaderProperty { value = value };
        if (max > min)
        {
            p.floatType = FloatType.Slider;
            p.rangeValues = new Vector2(min, max);
        }
        Add(g, p, reference, display);
    }

    // A 0/1 float, not a Boolean keyword: the importer sets the same names on the hand-written shader.
    static void Toggle(GraphData g, string reference, string display, bool on) =>
        Enum(g, reference, display, on ? 1 : 0, new[] { "Off", "On" }, new[] { 0, 1 });

    static void Enum(GraphData g, string reference, string display, int value, string[] names, int[] values)
    {
        var p = new Vector1ShaderProperty { value = value, floatType = FloatType.Enum, enumType = EnumType.Enum };
        p.enumNames = names.ToList();
        p.enumValues = values.ToList();
        Add(g, p, reference, display);
    }

    static void Colour(GraphData g, string reference, string display, Color value) =>
        Add(g, new ColorShaderProperty { value = value }, reference, display);

    static void Vector(GraphData g, string reference, string display, Vector4 value) =>
        Add(g, new Vector4ShaderProperty { value = value }, reference, display);

    static void Texture(GraphData g, string reference, string display, Texture2DShaderProperty.DefaultType type) =>
        Add(g, new Texture2DShaderProperty { defaultType = type, useTilingAndOffset = false }, reference, display);

    // ---- nodes ------------------------------------------------------------------------------------------------------

    static T Place<T>(GraphData g, T node, float x, float y) where T : AbstractMaterialNode
    {
        var state = node.drawState;
        state.position = new Rect(x, y, 0f, 0f);
        state.expanded = true;
        node.drawState = state;
        g.AddNode(node);
        return node;
    }

    static T Space<T>(T node, CoordinateSpace space) where T : GeometryNode
    {
        typeof(GeometryNode).GetField("m_Space", BindingFlags.NonPublic | BindingFlags.Instance).SetValue(node, space);
        return node;
    }

    static ScreenPositionNode PixelPosition()
    {
        var node = new ScreenPositionNode();
        typeof(ScreenPositionNode).GetField("m_ScreenSpaceType", BindingFlags.NonPublic | BindingFlags.Instance).SetValue(node, ScreenSpaceType.Pixel);
        return node;
    }

    struct Pin
    {
        public string name;
        public int size; // 1, 3, 4; 0 = boolean
        public bool output;
    }

    static Pin In1(string n) => new Pin { name = n, size = 1 };
    static Pin In3(string n) => new Pin { name = n, size = 3 };
    static Pin In4(string n) => new Pin { name = n, size = 4 };
    static Pin InBool(string n) => new Pin { name = n, size = 0 };
    static Pin Out1(string n) => new Pin { name = n, size = 1, output = true };
    static Pin Out3(string n) => new Pin { name = n, size = 3, output = true };

    static CustomFunctionNode Function(GraphData g, string file, string name, float x, float y, Pin[] inputs, Pin[] outputs)
    {
        var node = new CustomFunctionNode
        {
            sourceType = HlslSourceType.File,
            functionName = name,
            functionSource = AssetDatabase.AssetPathToGUID(Shaders + file),
        };
        if (string.IsNullOrEmpty(node.functionSource))
            throw new FileNotFoundException(Shaders + file);
        int id = 0;
        foreach (Pin pin in inputs.Concat(outputs))
        {
            SlotType type = pin.output ? SlotType.Output : SlotType.Input;
            MaterialSlot slot;
            if (pin.size == 0) slot = new BooleanMaterialSlot(id, pin.name, pin.name, type, true);
            else if (pin.size == 1) slot = new Vector1MaterialSlot(id, pin.name, pin.name, type, 0f);
            else if (pin.size == 3) slot = new Vector3MaterialSlot(id, pin.name, pin.name, type, Vector3.zero);
            else slot = new Vector4MaterialSlot(id, pin.name, pin.name, type, Vector4.zero);
            node.AddSlot(slot);
            id++;
        }
        return Place(g, node, x, y);
    }

    static int SlotId(AbstractMaterialNode node, string name)
    {
        var slots = new List<MaterialSlot>();
        node.GetSlots(slots);
        foreach (MaterialSlot s in slots)
            if (s.shaderOutputName == name) return s.id;
        throw new KeyNotFoundException(node.name + " has no slot " + name);
    }

    static void Wire(GraphData g, AbstractMaterialNode from, int fromSlot, AbstractMaterialNode to, string toSlot)
    {
        if (g.Connect(from.GetSlotReference(fromSlot), to.GetSlotReference(SlotId(to, toSlot))) == null)
            throw new InvalidOperationException("cannot connect " + from.name + " to " + to.name + "." + toSlot);
    }

    static void ToBlock(GraphData g, AbstractMaterialNode from, string fromSlot, BlockFieldDescriptor field)
    {
        BlockNode block = g.GetNodes<BlockNode>().FirstOrDefault(b => b.descriptor.Equals(field));
        if (block == null) throw new KeyNotFoundException("no block " + field.name);
        if (g.Connect(from.GetSlotReference(SlotId(from, fromSlot)), block.GetSlotReference(0)) == null)
            throw new InvalidOperationException("cannot connect " + from.name + "." + fromSlot + " to block " + field.name);
    }
}
