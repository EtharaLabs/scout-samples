"""Read and write graphs in GEXF format.

.. warning::
    This parser uses the standard xml library present in Python, which is
    insecure - see :external+python:mod:`xml` for additional information.
    Only parse GEFX files you trust.

GEXF (Graph Exchange XML Format) is a language for describing complex
network structures, their associated data and dynamics.

This implementation does not support mixed graphs (directed and
undirected edges together).

Format
------
GEXF is an XML format.  See http://gexf.net/schema.html for the
specification and http://gexf.net/basic.html for examples.
"""

import itertools
import numbers
import time
from xml.etree.ElementTree import (
    Element,
    ElementTree,
    SubElement,
    register_namespace,
    tostring,
)

import networkx as nx
from networkx.utils import open_file

__all__ = ["write_gexf", "read_gexf", "relabel_gexf_graph", "generate_gexf"]


@open_file(1, mode="wb")
def write_gexf(G, path, encoding="utf-8", prettyprint=True, version="1.2draft"):
    """Write G in GEXF format to path.

    "GEXF (Graph Exchange XML Format) is a language for describing
    complex networks structures, their associated data and dynamics" [1]_.

    Node attributes are checked according to the version of the GEXF
    schemas used for parameters which are not user defined,
    e.g. visualization 'viz' [2]_. See example for usage.

    .. warning::

       The `GEXF specification <https://gexf.net/schema.html>`_ reserves some
       keywords (e.g. ``id``, ``pid``, ``label``, etc.) for specifying node/edge
       metadata in the file format. Ensure NetworkX node/edge attribute names
       do not use these special keywords to guarantee all attributes are preserved
       as expected when roundtripping to/from GEXF format.

    Parameters
    ----------
    G : graph
       A NetworkX graph
    path : file or string
       File or file name to write.
       File names ending in .gz or .bz2 will be compressed.
    encoding : string (optional, default: 'utf-8')
       Encoding for text data.
    prettyprint : bool (optional, default: True)
       If True use line breaks and indenting in output XML.
    version: string (optional, default: '1.2draft')
       The version of GEXF to be used for nodes attributes checking

    Examples
    --------
    >>> G = nx.path_graph(4)
    >>> nx.write_gexf(G, "test.gexf")

    # visualization data
    >>> G.nodes[0]["viz"] = {"size": 54}
    >>> G.nodes[0]["viz"]["position"] = {"x": 0, "y": 1}
    >>> G.nodes[0]["viz"]["color"] = {"r": 0, "g": 0, "b": 256}


    Notes
    -----
    This implementation does not support mixed graphs (directed and undirected
    edges together).

    The node id attribute is set to be the string of the node label.
    If you want to specify an id use set it as node data, e.g.
    node['a']['id']=1 to set the id of node 'a' to 1.

    References
    ----------
    .. [1] GEXF File Format, http://gexf.net/
    .. [2] GEXF schema, http://gexf.net/schema.html
    """
    writer = GEXFWriter(encoding=encoding, prettyprint=prettyprint, version=version)
    writer.add_graph(G)
    writer.write(path)


def generate_gexf(G, encoding="utf-8", prettyprint=True, version="1.2draft"):
    """Generate lines of GEXF format representation of G.

    "GEXF (Graph Exchange XML Format) is a language for describing
    complex networks structures, their associated data and dynamics" [1]_.

    Parameters
    ----------
    G : graph
    A NetworkX graph
    encoding : string (optional, default: 'utf-8')
    Encoding for text data.
    prettyprint : bool (optional, default: True)
    If True use line breaks and indenting in output XML.
    version : string (default: 1.2draft)
    Version of GEFX File Format (see http://gexf.net/schema.html)
    Supported values: "1.1draft", "1.2draft"


    Examples
    --------
    >>> G = nx.path_graph(4)
    >>> linefeed = chr(10)  # linefeed=\n
    >>> s = linefeed.join(nx.generate_gexf(G))
    >>> for line in nx.generate_gexf(G):  # doctest: +SKIP
    ...     print(line)

    Notes
    -----
    This implementation does not support mixed graphs (directed and undirected
    edges together).

    The node id attribute is set to be the string of the node label.
    If you want to specify an id use set it as node data, e.g.
    node['a']['id']=1 to set the id of node 'a' to 1.

    References
    ----------
    .. [1] GEXF File Format, https://gephi.org/gexf/format/
    """
    writer = GEXFWriter(encoding=encoding, prettyprint=prettyprint, version=version)
    writer.add_graph(G)
    yield from str(writer).splitlines()


@open_file(0, mode="rb")
@nx._dispatchable(graphs=None, returns_graph=True)
def read_gexf(path, node_type=None, relabel=False, version="1.2draft"):
    """Read graph in GEXF format from path.

    "GEXF (Graph Exchange XML Format) is a language for describing
    complex networks structures, their associated data and dynamics" [1]_.

    Parameters
    ----------
    path : file or string
       Filename or file handle to read.
       Filenames ending in .gz or .bz2 will be decompressed.
    node_type: Python type (default: None)
       Convert node ids to this type if not None.
    relabel : bool (default: False)
       If True relabel the nodes to use the GEXF node "label" attribute
       instead of the node "id" attribute as the NetworkX node label.
    version : string (default: 1.2draft)
    Version of GEFX File Format (see http://gexf.net/schema.html)
       Supported values: "1.1draft", "1.2draft"

    Returns
    -------
    graph: NetworkX graph
        If no parallel edges are found a Graph or DiGraph is returned.
        Otherwise a MultiGraph or MultiDiGraph is returned.

    Notes
    -----
    This implementation does not support mixed graphs (directed and undirected
    edges together).

    The whole <graph> element is parsed before the graph is built, so the
    attribute declarations (<attributes> elements) apply to all nodes and
    edges wherever they appear in the file. Incomplete declarations are
    accepted: an attribute without a type is read as a string and an
    attribute without a title is named by its id. The value of an attribute
    that is not declared at all is read as a string and stored under the id
    of the attribute. The default value of a (static) attribute applies to
    the nodes or edges without a value for the attribute. The default values
    are also stored in ``G.graph["node_default"]`` and
    ``G.graph["edge_default"]``. Without a declared default edge type, the
    graph is directed if all its edges are declared directed.

    Times (e.g. "start" and "end" or the bounds of spells) are converted
    according to the "timeformat" of the graph, and may be missing to
    represent open-ended intervals, in which case they are None.

    References
    ----------
    .. [1] GEXF File Format, http://gexf.net/
    """
    reader = GEXFReader(node_type=node_type, version=version)
    if relabel:
        G = relabel_gexf_graph(reader(path))
    else:
        G = reader(path)
    return G


class GEXF:
    versions = {
        "1.1draft": {
            "NS_GEXF": "http://www.gexf.net/1.1draft",
            "NS_VIZ": "http://www.gexf.net/1.1draft/viz",
            "NS_XSI": "http://www.w3.org/2001/XMLSchema-instance",
            "SCHEMALOCATION": " ".join(
                [
                    "http://www.gexf.net/1.1draft",
                    "http://www.gexf.net/1.1draft/gexf.xsd",
                ]
            ),
            "VERSION": "1.1",
        },
        "1.2draft": {
            "NS_GEXF": "http://www.gexf.net/1.2draft",
            "NS_VIZ": "http://www.gexf.net/1.2draft/viz",
            "NS_XSI": "http://www.w3.org/2001/XMLSchema-instance",
            "SCHEMALOCATION": " ".join(
                [
                    "http://www.gexf.net/1.2draft",
                    "http://www.gexf.net/1.2draft/gexf.xsd",
                ]
            ),
            "VERSION": "1.2",
        },
        "1.3": {
            "NS_GEXF": "http://gexf.net/1.3",
            "NS_VIZ": "http://gexf.net/1.3/viz",
            "NS_XSI": "http://w3.org/2001/XMLSchema-instance",
            "SCHEMALOCATION": " ".join(
                [
                    "http://gexf.net/1.3",
                    "http://gexf.net/1.3/gexf.xsd",
                ]
            ),
            "VERSION": "1.3",
        },
    }

    def construct_types(self):
        types = [
            (int, "integer"),
            (float, "float"),
            (float, "double"),
            (bool, "boolean"),
            (list, "string"),
            (dict, "string"),
            (int, "long"),
            (str, "liststring"),
            (str, "anyURI"),
            (str, "string"),
        ]

        # These additions to types allow writing numpy types
        try:
            import numpy as np
        except ImportError:
            pass
        else:
            # prepend so that python types are created upon read (last entry wins)
            types = [
                (np.float64, "float"),
                (np.float32, "float"),
                (np.float16, "float"),
                (np.int_, "int"),
                (np.int8, "int"),
                (np.int16, "int"),
                (np.int32, "int"),
                (np.int64, "int"),
                (np.uint8, "int"),
                (np.uint16, "int"),
                (np.uint32, "int"),
                (np.uint64, "int"),
                (np.int_, "int"),
                (np.intc, "int"),
                (np.intp, "int"),
            ] + types

        self.xml_type = dict(types)
        self.python_type = dict(reversed(a) for a in types)

    # http://www.w3.org/TR/xmlschema-2/#boolean
    convert_bool = {
        "true": True,
        "false": False,
        "True": True,
        "False": False,
        "0": False,
        0: False,
        "1": True,
        1: True,
    }

    def set_version(self, version):
        d = self.versions.get(version)
        if d is None:
            raise nx.NetworkXError(f"Unknown GEXF version {version}.")
        self.NS_GEXF = d["NS_GEXF"]
        self.NS_VIZ = d["NS_VIZ"]
        self.NS_XSI = d["NS_XSI"]
        self.SCHEMALOCATION = d["SCHEMALOCATION"]
        self.VERSION = d["VERSION"]
        self.version = version


class GEXFWriter(GEXF):
    # class for writing GEXF format files
    # use write_gexf() function
    def __init__(
        self, graph=None, encoding="utf-8", prettyprint=True, version="1.2draft"
    ):
        self.construct_types()
        self.prettyprint = prettyprint
        self.encoding = encoding
        self.set_version(version)
        self.xml = Element(
            "gexf",
            {
                "xmlns": self.NS_GEXF,
                "xmlns:xsi": self.NS_XSI,
                "xsi:schemaLocation": self.SCHEMALOCATION,
                "version": self.VERSION,
            },
        )

        # Make meta element a non-graph element
        # Also add lastmodifieddate as attribute, not tag
        meta_element = Element("meta")
        subelement_text = f"NetworkX {nx.__version__}"
        SubElement(meta_element, "creator").text = subelement_text
        meta_element.set("lastmodifieddate", time.strftime("%Y-%m-%d"))
        self.xml.append(meta_element)

        register_namespace("viz", self.NS_VIZ)

        # counters for edge and attribute identifiers
        self.edge_id = itertools.count()
        self.attr_id = itertools.count()
        self.all_edge_ids = set()
        # the <attribute> element of each declared attribute
        self.attr_elements = {}
        # default attributes are stored in dictionaries
        self.attr = {}
        self.attr["node"] = {}
        self.attr["edge"] = {}
        self.attr["node"]["dynamic"] = {}
        self.attr["node"]["static"] = {}
        self.attr["edge"]["dynamic"] = {}
        self.attr["edge"]["static"] = {}

        if graph is not None:
            self.add_graph(graph)

    def __str__(self):
        if self.prettyprint:
            self.indent(self.xml)
        s = tostring(self.xml).decode(self.encoding)
        return s

    def add_graph(self, G):
        # first pass through G collecting edge ids
        for u, v, dd in G.edges(data=True):
            eid = dd.get("id")
            if eid is not None:
                self.all_edge_ids.add(str(eid))
        # set graph attributes
        if G.graph.get("mode") == "dynamic":
            mode = "dynamic"
        else:
            mode = "static"
        # Add a graph element to the XML
        if G.is_directed():
            default = "directed"
        else:
            default = "undirected"
        name = str(G.graph.get("name", ""))
        graph_element = Element("graph", defaultedgetype=default, mode=mode, name=name)
        self.graph_element = graph_element
        self.add_nodes(G, graph_element)
        self.add_edges(G, graph_element)
        self.xml.append(graph_element)

    def add_nodes(self, G, graph_element):
        nodes_element = Element("nodes")
        for node, data in G.nodes(data=True):
            node_data = data.copy()
            node_id = str(node_data.pop("id", node))
            kw = {"id": node_id}
            label = str(node_data.pop("label", node))
            kw["label"] = label
            try:
                pid = node_data.pop("pid")
                kw["pid"] = str(pid)
            except KeyError:
                pass
            try:
                start = node_data.pop("start")
                kw["start"] = str(start)
                self.alter_graph_mode_timeformat(start)
            except KeyError:
                pass
            try:
                end = node_data.pop("end")
                kw["end"] = str(end)
                self.alter_graph_mode_timeformat(end)
            except KeyError:
                pass
            # add node element with attributes
            node_element = Element("node", **kw)
            # add node element and attr subelements
            default = G.graph.get("node_default", {})
            node_data = self.add_parents(node_element, node_data)
            if self.VERSION == "1.1":
                node_data = self.add_slices(node_element, node_data)
            else:
                node_data = self.add_spells(node_element, node_data)
            node_data = self.add_viz(node_element, node_data)
            node_data = self.add_attributes("node", node_element, node_data, default)
            nodes_element.append(node_element)
        graph_element.append(nodes_element)

    def add_edges(self, G, graph_element):
        def edge_key_data(G):
            # helper function to unify multigraph and graph edge iterator
            if G.is_multigraph():
                for u, v, key, data in G.edges(data=True, keys=True):
                    edge_data = data.copy()
                    edge_data.update(key=key)
                    edge_id = edge_data.pop("id", None)
                    if edge_id is None:
                        edge_id = next(self.edge_id)
                        while str(edge_id) in self.all_edge_ids:
                            edge_id = next(self.edge_id)
                        self.all_edge_ids.add(str(edge_id))
                    yield u, v, edge_id, edge_data
            else:
                for u, v, data in G.edges(data=True):
                    edge_data = data.copy()
                    edge_id = edge_data.pop("id", None)
                    if edge_id is None:
                        edge_id = next(self.edge_id)
                        while str(edge_id) in self.all_edge_ids:
                            edge_id = next(self.edge_id)
                        self.all_edge_ids.add(str(edge_id))
                    yield u, v, edge_id, edge_data

        edges_element = Element("edges")
        for u, v, key, edge_data in edge_key_data(G):
            kw = {"id": str(key)}
            try:
                edge_label = edge_data.pop("label")
                kw["label"] = str(edge_label)
            except KeyError:
                pass
            try:
                edge_weight = edge_data.pop("weight")
                kw["weight"] = str(edge_weight)
            except KeyError:
                pass
            try:
                edge_type = edge_data.pop("type")
                kw["type"] = str(edge_type)
            except KeyError:
                pass
            try:
                start = edge_data.pop("start")
                kw["start"] = str(start)
                self.alter_graph_mode_timeformat(start)
            except KeyError:
                pass
            try:
                end = edge_data.pop("end")
                kw["end"] = str(end)
                self.alter_graph_mode_timeformat(end)
            except KeyError:
                pass
            source_id = str(G.nodes[u].get("id", u))
            target_id = str(G.nodes[v].get("id", v))
            edge_element = Element("edge", source=source_id, target=target_id, **kw)
            default = G.graph.get("edge_default", {})
            if self.VERSION == "1.1":
                edge_data = self.add_slices(edge_element, edge_data)
            else:
                edge_data = self.add_spells(edge_element, edge_data)
            edge_data = self.add_viz(edge_element, edge_data)
            edge_data = self.add_attributes("edge", edge_element, edge_data, default)
            edges_element.append(edge_element)
        graph_element.append(edges_element)

    def add_attributes(self, node_or_edge, xml_obj, data, default):
        # Add attrvalues to node or edge
        attvalues = Element("attvalues")
        if len(data) == 0:
            return data
        mode = "static"
        for k, v in data.items():
            # rename generic multigraph key to avoid any name conflict
            if k == "key":
                k = "networkx_key"
            val_type = type(v)
            if val_type not in self.xml_type:
                raise TypeError(f"attribute value type is not allowed: {val_type}")
            if isinstance(v, list):
                # dynamic data: a list of (value, start, end) triples
                mode = "dynamic"
                attr_type = None
                for val, start, end in v:
                    if type(val) not in self.xml_type:
                        raise TypeError(
                            f"attribute value type is not allowed: {type(val)}"
                        )
                    # declare a type that fits all the values
                    attr_type = _general_xml_type(attr_type, self.xml_type[type(val)])
                    self.alter_graph_mode_timeformat(start)
                    self.alter_graph_mode_timeformat(end)
                if attr_type is None:  # no values
                    continue
                attr_id = self.get_attr_id(str(k), attr_type, node_or_edge, default, mode)
                for val, start, end in v:
                    e = Element("attvalue")
                    e.attrib["for"] = attr_id
                    e.attrib["value"] = str(val)
                    # Handle nan, inf, -inf differently
                    if isinstance(val, float):
                        if e.attrib["value"] == "inf":
                            e.attrib["value"] = "INF"
                        elif e.attrib["value"] == "nan":
                            e.attrib["value"] = "NaN"
                        elif e.attrib["value"] == "-inf":
                            e.attrib["value"] = "-INF"
                    if start is not None:
                        e.attrib["start"] = str(start)
                    if end is not None:
                        e.attrib["end"] = str(end)
                    attvalues.append(e)
            else:
                # static data
                mode = "static"
                attr_id = self.get_attr_id(
                    str(k), self.xml_type[val_type], node_or_edge, default, mode
                )
                e = Element("attvalue")
                e.attrib["for"] = attr_id
                if isinstance(v, bool):
                    e.attrib["value"] = str(v).lower()
                else:
                    e.attrib["value"] = str(v)
                    # Handle float nan, inf, -inf differently
                    if val_type is float:
                        if e.attrib["value"] == "inf":
                            e.attrib["value"] = "INF"
                        elif e.attrib["value"] == "nan":
                            e.attrib["value"] = "NaN"
                        elif e.attrib["value"] == "-inf":
                            e.attrib["value"] = "-INF"
                attvalues.append(e)
        xml_obj.append(attvalues)
        return data

    def get_attr_id(self, title, attr_type, edge_or_node, default, mode):
        # find the id of the attribute or generate a new id
        try:
            attr_id = self.attr[edge_or_node][mode][title]
        except KeyError:
            # generate new id
            new_id = str(next(self.attr_id))
            self.attr[edge_or_node][mode][title] = new_id
            attr_kwargs = {"id": new_id, "title": title, "type": attr_type}
            attribute = Element("attribute", **attr_kwargs)
            self.attr_elements[edge_or_node, mode, title] = attribute
            # add subelement for data default value if present
            default_title = default.get(title)
            if default_title is not None:
                default_element = Element("default")
                default_element.text = str(default_title)
                attribute.append(default_element)
            # new insert it into the XML
            attributes_element = None
            for a in self.graph_element.findall("attributes"):
                # find existing attributes element by class and mode
                a_class = a.get("class")
                a_mode = a.get("mode", "static")
                if a_class == edge_or_node and a_mode == mode:
                    attributes_element = a
            if attributes_element is None:
                # create new attributes element
                attr_kwargs = {"mode": mode, "class": edge_or_node}
                attributes_element = Element("attributes", **attr_kwargs)
                self.graph_element.insert(0, attributes_element)
            attributes_element.append(attribute)
            return new_id
        # The attribute is already declared, e.g. for the value of another node.
        # Make sure that its type fits this value too, so that the file can be
        # read back (e.g. integer and float values are declared as double).
        attribute = self.attr_elements[edge_or_node, mode, title]
        declared = attribute.get("type")
        general = _general_xml_type(declared, attr_type)
        if general != declared:
            attribute.set("type", general)
        return attr_id

    def add_viz(self, element, node_data):
        viz = node_data.pop("viz", False)
        if viz:
            color = viz.get("color")
            if color is not None:
                if self.VERSION == "1.1":
                    e = Element(
                        f"{{{self.NS_VIZ}}}color",
                        r=str(color.get("r")),
                        g=str(color.get("g")),
                        b=str(color.get("b")),
                    )
                else:
                    e = Element(
                        f"{{{self.NS_VIZ}}}color",
                        r=str(color.get("r")),
                        g=str(color.get("g")),
                        b=str(color.get("b")),
                        a=str(color.get("a", 1.0)),
                    )
                element.append(e)

            size = viz.get("size")
            if size is not None:
                e = Element(f"{{{self.NS_VIZ}}}size", value=str(size))
                element.append(e)

            thickness = viz.get("thickness")
            if thickness is not None:
                e = Element(f"{{{self.NS_VIZ}}}thickness", value=str(thickness))
                element.append(e)

            shape = viz.get("shape")
            if shape is not None:
                if shape.startswith("http"):
                    e = Element(
                        f"{{{self.NS_VIZ}}}shape", value="image", uri=str(shape)
                    )
                else:
                    e = Element(f"{{{self.NS_VIZ}}}shape", value=str(shape))
                element.append(e)

            position = viz.get("position")
            if position is not None:
                # omit missing coordinates (they default to 0)
                coordinates = {
                    c: str(position[c])
                    for c in ("x", "y", "z")
                    if position.get(c) is not None
                }
                e = Element(f"{{{self.NS_VIZ}}}position", **coordinates)
                element.append(e)
        return node_data

    def add_parents(self, node_element, node_data):
        parents = node_data.pop("parents", False)
        if parents:
            parents_element = Element("parents")
            for p in parents:
                e = Element("parent")
                e.attrib["for"] = str(p)
                parents_element.append(e)
            node_element.append(parents_element)
        return node_data

    def add_slices(self, node_or_edge_element, node_or_edge_data):
        slices = node_or_edge_data.pop("slices", False)
        if slices:
            slices_element = Element("slices")
            for start, end in slices:
                e = Element("slice", start=str(start), end=str(end))
                slices_element.append(e)
            node_or_edge_element.append(slices_element)
        return node_or_edge_data

    def add_spells(self, node_or_edge_element, node_or_edge_data):
        spells = node_or_edge_data.pop("spells", False)
        if spells:
            spells_element = Element("spells")
            for start, end in spells:
                e = Element("spell")
                if start is not None:
                    e.attrib["start"] = str(start)
                    self.alter_graph_mode_timeformat(start)
                if end is not None:
                    e.attrib["end"] = str(end)
                    self.alter_graph_mode_timeformat(end)
                spells_element.append(e)
            node_or_edge_element.append(spells_element)
        return node_or_edge_data

    def alter_graph_mode_timeformat(self, start_or_end):
        # If 'start' or 'end' appears, set timeformat
        if start_or_end is not None:
            if isinstance(start_or_end, str):
                timeformat = "date"
            elif isinstance(start_or_end, numbers.Integral):
                timeformat = "long"
            elif isinstance(start_or_end, numbers.Real):
                timeformat = "double"
            else:
                raise nx.NetworkXError(
                    "timeformat should be of the type int, float or str"
                )
            # times of type int are also valid for the double timeformat:
            # keep it so that the times of type float can still be read
            current = self.graph_element.get("timeformat")
            if not (timeformat == "long" and current == "double"):
                self.graph_element.set("timeformat", timeformat)
            # If Graph mode is static, alter to dynamic
            if self.graph_element.get("mode") == "static":
                self.graph_element.set("mode", "dynamic")

    def write(self, fh):
        # Serialize graph G in GEXF to the open fh
        if self.prettyprint:
            self.indent(self.xml)
        document = ElementTree(self.xml)
        document.write(fh, encoding=self.encoding, xml_declaration=True)

    def indent(self, elem, level=0):
        # in-place prettyprint formatter
        i = "\n" + "  " * level
        if len(elem):
            if not elem.text or not elem.text.strip():
                elem.text = i + "  "
            if not elem.tail or not elem.tail.strip():
                elem.tail = i
            for elem in elem:
                self.indent(elem, level + 1)
            if not elem.tail or not elem.tail.strip():
                elem.tail = i
        else:
            if level and (not elem.tail or not elem.tail.strip()):
                elem.tail = i


class GEXFReader(GEXF):
    # Class to read GEXF format files
    # use read_gexf() function
    #
    # Reading happens in two steps. First the <graph> element is parsed into
    # plain Python data (graph attributes, attribute declarations, nodes and
    # edges, see `parse_graph`). Then the NetworkX graph is built from that
    # data (see `build_graph`), once everything about the graph is known:
    # e.g. whether it has parallel edges and so needs to be a multigraph.

    # Python types for the GEXF attribute types which `GEXF.construct_types`
    # does not provide (e.g. types introduced in GEXF 1.3). Types unknown to
    # the reader are read as strings.
    extra_python_types = {
        "int": int,
        "byte": int,
        "short": int,
        "biginteger": int,
        "bigdecimal": float,
        "char": str,
        "date": str,
        "datetime": str,
        "dateTime": str,
    }

    def __init__(self, node_type=None, version="1.2draft"):
        self.construct_types()
        self.node_type = node_type
        # assume simple graph and test for multigraph on read
        self.simple_graph = True
        self.timeformat = None
        self.set_version(version)

    def __call__(self, stream):
        self.xml = ElementTree(file=stream)
        g = self.xml.find(f"{{{self.NS_GEXF}}}graph")
        if g is not None:
            return self.make_graph(g)
        # try all the versions
        for version in self.versions:
            self.set_version(version)
            g = self.xml.find(f"{{{self.NS_GEXF}}}graph")
            if g is not None:
                return self.make_graph(g)
        # Accept a file without (or with an unknown) GEXF namespace declaration
        root = self.xml.getroot()
        for g in root:
            if _local_name(g.tag) == "graph":
                self._set_namespace(_namespace(g.tag), root.get("version"))
                return self.make_graph(g)
        raise nx.NetworkXError("No <graph> element in GEXF file.")

    def _set_namespace(self, namespace, version=None):
        # Set the namespace of the GEXF elements for a file which does not use
        # the namespace of a known version. The version of the file decides
        # e.g. whether it uses slices (1.1) or spells (later versions).
        self.NS_GEXF = namespace
        if version is not None:
            version = str(version)
            self.VERSION = "1.1" if version.startswith("1.1") else version

    def _tag(self, name):
        # The qualified tag of a GEXF element
        return f"{{{self.NS_GEXF}}}{name}" if self.NS_GEXF else name

    def _viz_element(self, xml, name):
        # Find a viz element, also if the viz namespace of the file does not
        # match the version of the file.
        element = xml.find(f"{{{self.NS_VIZ}}}{name}")
        if element is None:
            for child in xml:
                if _local_name(child.tag) == name and "viz" in _namespace(child.tag):
                    return child
        return element

    def make_graph(self, graph_xml):
        """Returns the graph described by the GEXF <graph> element `graph_xml`."""
        return self.build_graph(self.parse_graph(graph_xml))

    # Parsing: XML -> plain data

    def parse_graph(self, graph_xml):
        """Parse a GEXF <graph> element into a dict of plain data.

        Returns a dict with keys:

        - "directed": whether the graph is directed,
        - "graph": the graph attributes,
        - "nodes": a list of ``(node, data)`` pairs,
        - "edges": a list of ``(source, target, key, data, edge_type)`` tuples,
        - "node_default", "edge_default": the default values of the static
          node and edge attributes,

        where `key` is the edge id (or the stored NetworkX multigraph key) and
        `edge_type` is the value of the "type" attribute of the edge (or None).
        """
        # timeformat
        self.timeformat = graph_xml.get("timeformat")
        if self.timeformat in ("date", "dateTime", "datetime"):
            self.timeformat = "string"

        # graph attributes
        graph = {}
        graph_name = graph_xml.get("name", "")
        if graph_name != "":
            graph["name"] = graph_name
        graph_start = graph_xml.get("start")
        if graph_start is not None:
            graph["start"] = graph_start
        graph_end = graph_xml.get("end")
        if graph_end is not None:
            graph["end"] = graph_end
        graph_mode = graph_xml.get("mode", "")
        if graph_mode == "dynamic":
            graph["mode"] = "dynamic"
        else:
            graph["mode"] = "static"

        # Node and edge attribute declarations. All of them are collected
        # before any attribute value is decoded, so they may appear anywhere
        # in the <graph> element.
        node_attr, node_default, edge_attr, edge_default = {}, {}, {}, {}
        # the default values of the static attributes, which apply to the
        # nodes and edges without a value of their own
        node_static_default, edge_static_default = {}, {}
        for a in graph_xml.findall(self._tag("attributes")):
            attr_class = a.get("class", "node")
            static = a.get("mode", "static") != "dynamic"
            if attr_class == "node":
                na, nd = self.find_gexf_attributes(a)
                node_attr.update(na)
                node_default.update(nd)
                if static:
                    node_static_default.update(nd)
                graph["node_default"] = node_default
            elif attr_class == "edge":
                ea, ed = self.find_gexf_attributes(a)
                edge_attr.update(ea)
                edge_default.update(ed)
                if static:
                    edge_static_default.update(ed)
            # attributes of other classes do not apply to nodes or edges

        # Hack to handle Gephi0.7beta bug: edges may hold a weight value
        # without a declaration. A declared "weight" attribute takes precedence.
        edge_attr.setdefault(
            "weight", {"type": "double", "mode": "static", "title": "weight"}
        )
        graph["edge_default"] = edge_default

        nodes = []
        nodes_element = graph_xml.find(self._tag("nodes"))
        if nodes_element is not None:
            for node_xml in nodes_element.findall(self._tag("node")):
                nodes.extend(self.parse_node(node_xml, node_attr))

        edges = []
        edges_element = graph_xml.find(self._tag("edges"))
        if edges_element is not None:
            for edge_xml in edges_element.findall(self._tag("edge")):
                edges.append(self.parse_edge(edge_xml, edge_attr))

        edgedefault = graph_xml.get("defaultedgetype", None)
        if edgedefault is None:
            # Without a declared default edge type, the graph is undirected
            # (the default) unless its edges are declared directed.
            edge_types = {edge_type for *_, edge_type in edges}
            directed = "directed" in edge_types and edge_types <= {"directed", "mutual"}
        else:
            directed = edgedefault == "directed"

        return {
            "directed": directed,
            "graph": graph,
            "nodes": nodes,
            "edges": edges,
            "node_default": node_static_default,
            "edge_default": edge_static_default,
        }

    def parse_node(self, node_xml, node_attr, node_pid=None):
        """Returns a list of the ``(node, data)`` pairs of a <node> element.

        The list holds the nodes nested in the node, if any, and then the node.
        """
        # get attributes and subattributues for node
        data = self.decode_attr_elements(node_attr, node_xml)
        data = self.add_parents(data, node_xml)  # add any parents
        if self.VERSION == "1.1":
            data = self.add_slices(data, node_xml)  # add slices
        else:
            data = self.add_spells(data, node_xml)  # add spells
        data = self.add_viz(data, node_xml)  # add viz
        data = self.add_start_end(data, node_xml)  # add start/end

        # find the node id and cast it to the appropriate type
        node_id = node_xml.get("id")
        node_label = node_xml.get("label")
        if node_id is None:
            # the id is required: fall back to the label of the node
            if node_label is None:
                raise nx.NetworkXError("GEXF node without id or label found.")
            node_id = node_label
        node_id = self._node(node_id)

        # every node should have a label
        if node_label is not None:
            data["label"] = node_label

        # parent node id
        node_pid = node_xml.get("pid", node_pid)
        if node_pid is not None:
            data["pid"] = self._node(node_pid)

        nodes = []
        # check for subnodes, recursive
        subnodes = node_xml.find(self._tag("nodes"))
        if subnodes is not None:
            for subnode_xml in subnodes.findall(self._tag("node")):
                nodes.extend(self.parse_node(subnode_xml, node_attr, node_pid=node_id))
        nodes.append((node_id, data))
        return nodes

    def parse_edge(self, edge_element, edge_attr):
        """Returns ``(source, target, key, data, edge_type)`` for an <edge>."""
        # Get source and target and recast type if required
        source = edge_element.get("source")
        target = edge_element.get("target")
        if source is None or target is None:
            raise nx.NetworkXError("GEXF edge without source or target found.")
        source = self._node(source)
        target = self._node(target)

        data = self.decode_attr_elements(edge_attr, edge_element)
        data = self.add_start_end(data, edge_element)

        if self.VERSION == "1.1":
            data = self.add_slices(data, edge_element)  # add slices
        else:
            data = self.add_spells(data, edge_element)  # add spells

        # GEXF stores edge ids as an attribute
        # NetworkX uses them as keys in multigraphs
        # if networkx_key is not specified as an attribute
        edge_id = edge_element.get("id")
        if edge_id is not None:
            data["id"] = edge_id

        # check if there is a 'multigraph_key' and use that as edge_id
        multigraph_key = data.pop("networkx_key", None)
        if multigraph_key is not None:
            edge_id = multigraph_key

        weight = edge_element.get("weight")
        if weight is not None:
            try:
                data["weight"] = float(weight)
            except ValueError:
                data["weight"] = weight

        edge_label = edge_element.get("label")
        if edge_label is not None:
            data["label"] = edge_label

        return source, target, edge_id, data, edge_element.get("type")

    # Building: plain data -> NetworkX graph

    def build_graph(self, graph_data):
        """Returns the NetworkX graph for data returned by `parse_graph`.

        The graph is a Graph or DiGraph, unless parallel edges are found,
        in which case it is a MultiGraph or MultiDiGraph.
        """
        directed = graph_data["directed"]
        edges = []
        for source, target, key, data, edge_type in graph_data["edges"]:
            # raise error if we find mixed directed and undirected edges
            if directed and edge_type == "undirected":
                raise nx.NetworkXError("Undirected edge found in directed graph.")
            if not directed and edge_type == "directed":
                raise nx.NetworkXError("Directed edge found in undirected graph.")
            edges.append((source, target, key, data))
            if edge_type == "mutual" and directed and source != target:
                edges.append((target, source, key, data.copy()))

        # look for parallel edges
        seen = set()
        self.simple_graph = True
        for source, target, *_ in edges:
            pair = (source, target) if directed else frozenset((source, target))
            if pair in seen:
                # seen this edge before - this is a multigraph
                self.simple_graph = False
                break
            seen.add(pair)

        if directed:
            G = nx.DiGraph() if self.simple_graph else nx.MultiDiGraph()
        else:
            G = nx.Graph() if self.simple_graph else nx.MultiGraph()
        G.graph.update(graph_data["graph"])
        for node, data in graph_data["nodes"]:
            G.add_node(node, **data)
        if self.simple_graph:
            G.add_edges_from((u, v, data) for u, v, _, data in edges)
        else:
            for u, v, key, data in edges:
                G.add_edge(u, v, key=key, **data)

        # The declared default values apply to the nodes and edges without
        # a value of their own.
        node_default = graph_data.get("node_default", {})
        if node_default:
            for data in G._node.values():
                for title, value in node_default.items():
                    data.setdefault(title, value)
        edge_default = graph_data.get("edge_default", {})
        if edge_default:
            if self.simple_graph:
                datadicts = (data for _, _, data in G.edges(data=True))
            else:
                datadicts = (data for *_, data in G.edges(keys=True, data=True))
            for data in datadicts:
                for title, value in edge_default.items():
                    data.setdefault(title, value)
        return G

    # Kept for backward compatibility: parse an element and add it to `G`.

    def add_node(self, G, node_xml, node_attr, node_pid=None):
        # add a single node (and its subnodes) with attributes to the graph
        for node, data in self.parse_node(node_xml, node_attr, node_pid=node_pid):
            G.add_node(node, **data)

    def add_edge(self, G, edge_element, edge_attr):
        # add an edge to the graph
        source, target, key, data, edge_type = self.parse_edge(edge_element, edge_attr)
        if G.is_directed() and edge_type == "undirected":
            raise nx.NetworkXError("Undirected edge found in directed graph.")
        if (not G.is_directed()) and edge_type == "directed":
            raise nx.NetworkXError("Directed edge found in undirected graph.")
        if G.has_edge(source, target):
            # seen this edge before - this is a multigraph
            self.simple_graph = False
        G.add_edge(source, target, key=key, **data)
        if edge_type == "mutual" and source != target:
            G.add_edge(target, source, key=key, **data)

    # Decoding of values

    def _node(self, node_id):
        # cast a node id to the requested node type
        if self.node_type is not None:
            return self.node_type(node_id)
        return node_id

    def _python_type(self, attr_type):
        # The Python type to convert values of a GEXF attribute type to
        python_type = self.python_type.get(attr_type)
        if python_type is None:
            python_type = self.extra_python_types.get(attr_type, str)
        return python_type

    def _convert(self, value, attr_type):
        # Convert an attribute value according to its declared type
        if attr_type == "boolean":
            try:
                return self.convert_bool[value]
            except KeyError:
                converted = self.convert_bool.get(str(value).strip().lower())
                if converted is None:
                    raise nx.NetworkXError(f"Invalid GEXF boolean value {value!r}.")
                return converted
        return self._python_type(attr_type)(value)

    def _convert_time(self, value):
        # Convert a time value (e.g. start or end) according to the timeformat
        if value is None:
            return None
        if self.timeformat is not None:
            try:
                return self._python_type(self.timeformat)(value)
            except ValueError:
                pass  # not in the declared format: infer the type below
        # no (matching) timeformat declared: use a number if the value is one
        for python_type in (int, float):
            try:
                return python_type(value)
            except ValueError:
                pass
        return value

    def add_start_end(self, data, xml):
        # start and end times
        node_start = xml.get("start")
        if node_start is not None:
            data["start"] = self._convert_time(node_start)
        node_end = xml.get("end")
        if node_end is not None:
            data["end"] = self._convert_time(node_end)
        return data

    def add_viz(self, data, node_xml):
        # add viz element for node
        viz = {}
        color = self._viz_element(node_xml, "color")
        if color is not None:
            if self.VERSION == "1.1":
                viz["color"] = {
                    "r": int(color.get("r")),
                    "g": int(color.get("g")),
                    "b": int(color.get("b")),
                }
            else:
                viz["color"] = {
                    "r": int(color.get("r")),
                    "g": int(color.get("g")),
                    "b": int(color.get("b")),
                    "a": float(color.get("a", 1)),
                }

        size = self._viz_element(node_xml, "size")
        if size is not None:
            viz["size"] = float(size.get("value"))

        thickness = self._viz_element(node_xml, "thickness")
        if thickness is not None:
            viz["thickness"] = float(thickness.get("value"))

        shape = self._viz_element(node_xml, "shape")
        if shape is not None:
            # the shape is the "value" attribute (written by `GEXFWriter`)
            viz["shape"] = shape.get("value", shape.get("shape"))
            if viz["shape"] == "image":
                viz["shape"] = shape.get("uri")

        position = self._viz_element(node_xml, "position")
        if position is not None:
            viz["position"] = {
                "x": float(position.get("x", 0)),
                "y": float(position.get("y", 0)),
                "z": float(position.get("z", 0)),
            }

        if len(viz) > 0:
            data["viz"] = viz
        return data

    def add_parents(self, data, node_xml):
        parents_element = node_xml.find(self._tag("parents"))
        if parents_element is not None:
            data["parents"] = []
            for p in parents_element.findall(self._tag("parent")):
                parent = p.get("for")
                data["parents"].append(self._node(parent))
        return data

    def add_slices(self, data, node_or_edge_xml):
        slices_element = node_or_edge_xml.find(self._tag("slices"))
        if slices_element is not None:
            data["slices"] = []
            for s in slices_element.findall(self._tag("slice")):
                start = s.get("start")
                end = s.get("end")
                data["slices"].append((start, end))
        return data

    def add_spells(self, data, node_or_edge_xml):
        spells_element = node_or_edge_xml.find(self._tag("spells"))
        if spells_element is not None:
            data["spells"] = []
            for s in spells_element.findall(self._tag("spell")):
                # a spell may be open-ended, without a start or an end
                start = self._convert_time(s.get("start"))
                end = self._convert_time(s.get("end"))
                data["spells"].append((start, end))
        return data

    def decode_attr_elements(self, gexf_keys, obj_xml):
        # Use the key information to decode the attr XML
        attr = {}
        # look for outer '<attvalues>' element
        attr_element = obj_xml.find(self._tag("attvalues"))
        if attr_element is not None:
            # loop over <attvalue> elements
            for a in attr_element.findall(self._tag("attvalue")):
                key = a.get("for")  # for is required
                if key is None:
                    key = a.get("id")  # GEXF 1.0 used id instead of for
                value = a.get("value")
                if key is None or value is None:
                    continue  # nothing to decode
                start, end = a.get("start"), a.get("end")
                try:  # should be in our gexf_keys dictionary
                    gexf_key = gexf_keys[key]
                except KeyError:
                    # The attribute is not declared: use its id as title and
                    # keep the value as a string
                    dynamic = start is not None or end is not None
                    mode = "dynamic" if dynamic else "static"
                    gexf_key = {"title": key, "type": "string", "mode": mode}
                title = gexf_key["title"]
                value = self._convert(value, gexf_key["type"])
                if gexf_key["mode"] == "dynamic":
                    # for dynamic graphs use list of three-tuples
                    # [(value1,start1,end1), (value2,start2,end2), etc]
                    start = self._convert_time(start)
                    end = self._convert_time(end)
                    if title in attr:
                        attr[title].append((value, start, end))
                    else:
                        attr[title] = [(value, start, end)]
                else:
                    # for static graphs just assign the value
                    attr[title] = value
        return attr

    def find_gexf_attributes(self, attributes_element):
        # Extract all the attributes and defaults
        attrs = {}
        defaults = {}
        mode = attributes_element.get("mode", "static")
        for k in attributes_element.findall(self._tag("attribute")):
            attr_id = k.get("id")
            title = k.get("title")
            atype = k.get("type", "string")
            if attr_id is None:
                if title is None:
                    continue  # an attribute that can not be referred to
                attr_id = title
            if title is None:
                title = attr_id
            attrs[attr_id] = {"title": title, "type": atype, "mode": mode}
            # check for the 'default' subelement of key element and add
            default = k.find(self._tag("default"))
            if default is not None:
                text = "" if default.text is None else default.text
                try:
                    defaults[title] = self._convert(text, atype)
                except (ValueError, nx.NetworkXError):
                    if text != "":
                        raise
                    # an empty default for e.g. a number: there is no default
        return attrs, defaults


# GEXF attribute types of integers and of floating point numbers
_INTEGER_XML_TYPES = {"int", "integer", "long"}
_FLOAT_XML_TYPES = {"float", "double"}


def _general_xml_type(type1, type2):
    """Returns a GEXF attribute type which fits the values of both types.

    A type is None if there are no values yet. Integer types are generalized
    to "long", a mix of integer and floating point types to "double" and
    other mixes of types to "string".
    """
    if type1 is None or type1 == type2:
        return type2
    numeric = _INTEGER_XML_TYPES | _FLOAT_XML_TYPES
    if type1 in _INTEGER_XML_TYPES and type2 in _INTEGER_XML_TYPES:
        return "long"
    if type1 in numeric and type2 in numeric:
        return "double"
    return "string"


def _local_name(tag):
    # The tag of an XML element without its namespace
    return tag.rpartition("}")[2]


def _namespace(tag):
    # The namespace of the tag of an XML element ("" if it has none)
    return tag[1:].partition("}")[0] if tag.startswith("{") else ""


def relabel_gexf_graph(G):
    """Relabel graph using "label" node keyword for node label.

    Parameters
    ----------
    G : graph
       A NetworkX graph read from GEXF data

    Returns
    -------
    H : graph
      A NetworkX graph with relabeled nodes

    Raises
    ------
    NetworkXError
        If node labels are missing or not unique while relabel=True.

    Notes
    -----
    This function relabels the nodes in a NetworkX graph with the
    "label" attribute.  It also handles relabeling the specific GEXF
    node attributes "parents", and "pid".
    """
    # build mapping of node labels, do some error checking
    try:
        mapping = [(u, G.nodes[u]["label"]) for u in G]
    except KeyError as err:
        raise nx.NetworkXError(
            "Failed to relabel nodes: missing node labels found. Use relabel=False."
        ) from err
    x, y = zip(*mapping)
    if len(set(y)) != len(G):
        raise nx.NetworkXError(
            "Failed to relabel nodes: duplicate node labels found. Use relabel=False."
        )
    mapping = dict(mapping)
    H = nx.relabel_nodes(G, mapping)
    # relabel attributes
    for n in G:
        m = mapping[n]
        H.nodes[m]["id"] = n
        H.nodes[m].pop("label")
        if "pid" in H.nodes[m]:
            H.nodes[m]["pid"] = mapping[G.nodes[n]["pid"]]
        if "parents" in H.nodes[m]:
            H.nodes[m]["parents"] = [mapping[p] for p in G.nodes[n]["parents"]]
    return H
