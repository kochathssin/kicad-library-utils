# --------------------------------------------------
#
# Altera Agilex Footprint Generator for Kicad 9.0.4
#
# Version 1.0 22.08.2025 Rolf Richter
# Version 1.1 02.09.2025 RR - updated to new KicadModTree 
#                             Pip install KicadModTree is loading an old version 
#
# --------------------------------------------------
# Reference:
# python pip install kicad-python
# python pip install KicadModTree
# https://pypi.org/project/KicadModTree/

import pandas
import sys
import os
import string
from openpyxl import load_workbook
# from pprint import pprint

sys.path.insert(0, '../../../kicad-footprint-generator/src/')          # kilibs
sys.path.insert(0, '../../../kicad-footprint-generator/')          # Scripts
sys.path.insert(0, '../../../kicad-footprint-generator/KicadModTree/nodes')          # Footprint_type
from KicadModTree import Footprint, FootprintType, KicadFileHandler, Text, RectLine, Line, Circle, Pad, Arc, Model, Property
from datetime import datetime



Kicad_Silk_layers = ['F.Fab', 'F.SilkS', 'B.Fab', 'B.SilkS']
mainfilename = "FPGA_Altera_Agilex_Footprints.xlsx"
Altera_Package_Path = "Altera_Package_Files/"
output_foldername = "FPGA_Altera.pretty/"

# -----------------------------
print("Loading Main Footprint Excel Sheet...")

try:
    mainbook = load_workbook(mainfilename)  # open the Main Excel Sheet with the information required for the Footprints
    mainsheet = mainbook['Sheet1']
except FileNotFoundError:
    sys.exit("The file " + mainfilename + " was not found.")

for row in mainsheet.iter_rows(min_row=3):        # skip header row
    main_row_data = [cell.value for cell in row]
    footprint_name = main_row_data[1]
    print("Footprint:", main_row_data[0] + " -", footprint_name)
    footprintfile_name = Altera_Package_Path+footprint_name + ".xlsx"

# Read Footprint files and generate all Symbols with the available packages
    try:
        fp = pandas.read_excel(footprintfile_name, sheet_name=None , header=3, na_filter=False,
                               dtype=str)  # column header are in row 1, load all sheets
    except FileNotFoundError:
        sys.exit("The file " + footprintfile_name + " was not found.")
    sheet_names = list(fp.keys())                    # sheet names of the footprint file
    # print(sheet_names)
    reader = None
    silk = None
    for sheets in sheet_names:                         # check if the footprint is in Symbolfile sheetname
        if "Top View - XY" in sheets:
            reader = fp[sheets].to_dict('records')
            coordinates = list(reader)
            # print("coorindates")
            # pprint(coordinates[0])
        if "Mechanics" in sheets:
            reader = fp[sheets].to_dict('records')
            silk = list(reader)
            # print("Mechanics")
            # pprint(silk[0])
    if silk is None:
        sys.exit("ERROR : Mechanics tab in File not found")
    if reader is None:
        sys.exit("ERROR : Top View - XY tab in File not found")

    # check column names
    # from https://pypi.org/project/KicadModTree/#:~:text=This%20repository%20contains%20scripts%20to%20
    #      generate%20custom%20KiCAD,this%20framework.%20Licence%3A%20GNU%20GPLv3%2B%20Maintainer%3A%20
    #      Thomas%20Pointhuber

    # init kicad footprint
    kicad_mod = Footprint(footprint_name,FootprintType.SMD)
    kicad_mod.setDescription(footprint_name)
    # kicad_mod.setTags("Altera FPGA")
    # kicad_mod.setProperty("Datasheet","https://www.intel.com/content/www/us/en/content-details/825670/m16a-896-
    #                        package-ball-coordinates-agilex-5-devices-and-agilex-3-devices.html")

    # set general values
        # Text
    pkgX = int(float(silk[0]["a"]) * -2)
    pkgY = int(float(silk[0]["b"]) * -2)   
    s1 = [1.0, 1.0]
    t1 = 0.15 * s1[0]
    if pkgX < 4.3 and pkgY > pkgX:
        s2 = [min(1.0, round(pkgY / 4.3, 2))] * 2  # Y size is greater, so rotate F.Fab reference
        fFabRefRot = -90
    else:
        s2 = [min(1.0, round(pkgX / 4.3, 2))] * 2
        fFabRefRot = 0        
    t2 = 0.15 * s2[0]
    kicad_mod.append(Property(name=Property.REFERENCE, text="REF**", at=[0, 0],
                    layer="F.SilkS", size=s1, thickness=t1))
    kicad_mod.append(Property(name=Property.VALUE, text=footprint_name, at=[0, 3],
                    layer="F.Fab", size=s1, thickness=t1))
    kicad_mod.append(Text(text='${REFERENCE}', at=[0, 0],
                      layer="F.Fab", size=s2, thickness=t2, rotation=fFabRefRot))
    
    # kicad_mod.append(Text(text=footprint_name, at=[0, 3], layer='F.Fab'))
    # kicad_mod.append(Text(text="Package Coordinates: " + main_row_data[2], at=[0, -6], layer='F.Fab'))
    # kicad_mod.append(Text(text="Package Drawing:" + main_row_data[3], at=[0, -9], layer='F.Fab'))
    # kicad_mod.append(Text(text="Version :" + datetime.today().strftime('%Y%m%d'), at=[0, -12], layer='F.Fab'))
    kicad_mod.append(Text(text="Warranty : The KiCad libraries are provided in the hope that they will be useful" +
                     "but are provided without warranty of any kind, express or implied.", at=[0, -3], layer='F.Fab'))
  
    # create silscreen
    for s in silk:
        if s["layer"] not in Kicad_Silk_layers:
            print("Error in Layer definition ", s["layer"])
            print("possible Layers are", Kicad_Silk_layers)
            continue
        if s["Type"] == "rect":
            kicad_mod.append(RectLine(start=[s["a"], s["b"]], end=[s["c"], s["d"]], layer=s["layer"]))
        elif s["Type"] == "line":
            kicad_mod.append(Line(start=[s["a"], s["b"]], end=[s["c"], s["d"]], layer=s["layer"]))
        elif s["Type"] == "circle":
            kicad_mod.append(Circle(center=[s["a"], s["b"]], radius=float(s["c"]) / 2, layer=s["layer"]))
        elif s["Type"] == "arc":
            kicad_mod.append(Arc(start=[s["a"], s["b"]], center=[s["c"], s["d"]], angle=float(s["e"]),
                             layer=s["layer"]))

    # create courtyard
    kicad_mod.append(RectLine(start=[float(silk[0]["a"])-0.25, float(silk[0]["b"]) - 0.25],
                     end=[float(silk[0]["c"])+0.25, float(silk[0]["d"]) + 0.25], layer='F.CrtYd'))
    numpads = 0
    # create pads
    for pads in coordinates:
        # pprint(pads)
        numpads += 1
        smm = (float(pads["Mask Diameter"]) - float(pads["Pad Diameter"])) / 2
        if smm < 0 :
            smm = 0
        pads["Y coord"] = str(- float(pads["Y coord"]))  # invert Y coordinate
        kicad_mod.append(Pad(number=pads["Pin Number"], type=Pad.TYPE_SMT, shape=Pad.SHAPE_CIRCLE,
                         at=[pads["X coord"], pads["Y coord"]], size=[pads["Pad Diameter"], pads["Pad Diameter"]],
                         layers=Pad.LAYERS_SMT,
                         solder_mask_margin=smm))

    description_parts = [
            # device_config.metadata.description,
            f"{pkgX}x{pkgY}mm",
            f"{numpads} Ball",
            #            f"{sdesc}{layoutX}x{layoutY} Layout",
            # f"{pdesc}mm Pitch",
            f"generated with kicad-footprint-generator {os.path.basename(__file__)}",
            f"Datasheet: {main_row_data[2]}",
    ]
    kicad_mod.description = ", ".join(description_parts)

    kicad_mod.tags = ["BGA", str(numpads)]
    kicad_mod.tags += "1"                   # device_config.metadata.compatible_mpns
    packagename = [main_row_data[0]]
    kicad_mod.tags += packagename      # device_config.metadata.additional_tags // Package name

    # add 3D model
    kicad_mod.append(Model(filename="${KICAD9_3DMODEL_DIR}/" + footprint_name + ".wrl",
                           at=[0, 0, 0], scale=[1, 1, 1], rotate=[0, 0, 0]))

    # output kicad model
    file_handler = KicadFileHandler(kicad_mod)
    file_handler.writeFile(output_foldername + footprint_name + '.kicad_mod')
