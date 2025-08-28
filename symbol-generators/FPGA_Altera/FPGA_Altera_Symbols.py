'''-----------------------------------------------
#
# Altera Agilex Symbol Generator for Kicad 9.0.4
#
# Version 1.0  21.08.2025 Rolf Richter
# Version 1.1  26.08.2025 RR : pinmax alignment for rect modified for A5D - PWR Banks
# Version 1.2  27.08.2025 RR : Add Center Alignment for the Symbols
#                              added the Y and X-Center Alignment, value and Refdes stays at[0/0]
# Version 1.21 28.08.2025 RR : Adding alternative Pin names when pin name length > MAX_PIN_NAME_LENGTH
# Version 1.22 28.08.2025 RR : Adding unit names as this feature gets just available!!
#
#-----------------------------------------------
# https://www.kicad.org/libraries/license/
#
# Reference:
#  pip install kicad-python
#  pip install KicadModTree
#  copy kicad_sym.py from https://github.com/bobc/kicad-symgen/blob/master/symgen/common/kicad_sym.py
#                         https://github.com/bobc/kicad-symgen/blob/master/README.md
#
# https://gitlab.com/kicad/libraries/kicad-library-utils/-/blob/master/symbol-generators/example-generator.py?ref_type=heads
'''
import sys
import pandas
import math
from openpyxl import load_workbook
# from pprint import pprint
# from datetime import datetime

sys.path.insert(0, '../../common')
from kicad_sym import KicadLibrary, KicadSymbol, Pin, Rectangle, mil_to_mm, Text, TextEffect, AltFunction

Symbol_path = "Agilex_5E_Symbol_Files/"
libname = "FPGA_Altera_Agilex_5E"
footprintlibname = "FPGA_Altera_Agilex"
footprintfilename = "FPGA_Altera_Agilex_Footprints.xlsx"

Pin_type = ["line", "inverted", "clock", "inverted clock", "input low", "clock low", "output low"]
Pin_Property = ["input", "output", "bidirectional", "tri-state", "passive", "free", "unspecified",
                "power_in", "power output", "open collector", "open emitter", "unconnected"]
CSV_Pin_type = ["in"   , "out"   , "io"           , "tri"      , "pas"    , "nc"  , "tbd"        ,
                "pwr"    , "pwro"        , "oc"            , "oe"          , "nc"]
LEFT_SIDE = -1
RIGHT_SIDE = 1
MAX_PIN_NAME_LENGTH = 70      # Max Length of Pinnames before breaking into alternative

lib = KicadLibrary(libname + ".kicad_sym")
lib.symbols


def int2alp(value):             # code the Unit names from index 1 = "A", 2= "B", .. 27 = "AA"...
    s = ""
    value = value - 1           # start from 0
    while value >= 0:
        s = s + chr(65 + (value % 26))
        value -= 26
    return s


def Altera_Alt_pin_Functions(pin_name, optional):
    altfuncs = []
    altfunction = optional
    i = 0
    j = 0
    k = 0
    main_name = ""
    for x in altfunction:
        i = i + 1
        if x == ',' :
            k += 1
            # print(i,j,altfunction[j:i-1])
            if k == 1:
                main_name = pin_name + "_" + altfunction[j:i-1]
            else:
                altfuncs.append(AltFunction(pin_name+"_"+altfunction[j:i-1], "bidirectional"))
            j = i

    # print(i,j,altfunction[j:i-1])
    altfuncs.append(AltFunction(pin_name+"_"+altfunction[j:i-1], "bidirectional"))
    return main_name, altfuncs


# -----------------------------
print("Loading Main Excel Sheet...")
try:
    mainbook = load_workbook(libname+".xlsx")  # open the Main Excel Sheet with the information required for the symbol
    mainsheet = mainbook['Sheet1']
except FileNotFoundError:
    sys.exit("The file "+libname + ".xlsx was not found.")

# ----------------------------
print("Load Footprint definition file...")
try:
    footprints = pandas.read_excel(footprintfilename, header=1)  # Read available footprints
except FileNotFoundError:
    sys.exit("The file "+footprintfilename + " was not found.")
fp = footprints.to_dict('records')
fps = list(fp)
# pprint(fp)

# ----------------------------
for row in mainsheet.iter_rows(min_row=3):        # skip header row
    main_row_data = [cell.value for cell in row]
    symbolname = main_row_data[0]                  # column 0 : Symbol file name
    if symbolname is None:
        continue
    symbolfilename = Symbol_path + symbolname
    # print("Symbol : ",symbolname)
    symbolfilename = symbolfilename + ".xlsx"

    # Read Symbol files and generate all Symbols with the available packages
    try:
        symbols = pandas.read_excel(symbolfilename, sheet_name=None , header=1, na_filter=False,
                                    dtype=str)  # column header are in row 1, load all sheets
    except FileNotFoundError:
        sys.exit("The file "+symbolfilename + " was not found.")
    sheet_names = list(symbols.keys())                    # sheet names of the symbol file
    # print("sheetnames:")
    # pprint(sheet_names)

    for footprint in fps:                                 # over all footprints
        for sheets in sheet_names:                         # check if the footprint is in Symbolfile sheetname
            if footprint["Footprint"] not in sheets:
                continue
            print("Symbol: ", symbolname+"-"+footprint["Footprint"])
            # print (footprint["Footprint"] + " : " + sheets)
            reader = symbols[sheets].to_dict('records')
            sympins = list(reader)
            Pad_Number = footprint["Footprint"]          # Package Name like "B23B"
            side = LEFT_SIDE
            if 'Pin type' in symbols[sheets]:
                is_pin_type_available = True
            else:
                is_pin_type_available = False
                print("    Missing Column Pin type --> setting all pin types to bidirection")

            symwidth = 1000
            extendsymwidth = 0               # if pin names are longer than the default width, extend to the right
            font_width = 45                  # default font 45 mil / char
            pin_max = 100                    # max symbol pins per side

            new_symbol = KicadSymbol.new(symbolname+"-"+footprint["Footprint"], libname)
            lib.symbols.append(new_symbol)
            new_symbol.add_default_properties()
            ref = new_symbol.get_property("Reference")
            ref.value = "U"
            ref.posx = 0
            ref.posy = mil_to_mm(50)
            val = new_symbol.get_property("Value")
            val.posx = 0
            val.posy = mil_to_mm(-50)
            fp = new_symbol.get_property("Footprint")
            fp.value = footprintlibname+":"+footprint["Footprint File"]
            fp = new_symbol.get_property("Datasheet")
            fp.value = main_row_data[1]                             # column 3 of main_row contains the Datasheet link
            fp = new_symbol.get_property("ki_keywords")
            fp.value = "FPGA Altera Agilex"
            fp = new_symbol.get_property("Description")
            fp.value = main_row_data[6] + " - "+footprint["Footprint"] + " Package"
            # print(main_row_data[6] + " - " + footprint["Footprint"]+ " Package")

    # read the symbol information to detect max height and max width
            max_height = {}
            max_width = {}
            symname = ""
            pin_count = 0
            pin_max_left = 0
            symnum = 1
            rotation = 0
            extendsymwidth = 0
            previous_pin_name = ""
            previous_bank_name = ""          # store the previous bank name
            for sp in sympins:
                if sp["Pin Name/Function"] == "DNU" or sp["Pin Name/Function"] == "NC":
                    continue
                if sp["Bank Number"] == "":
                    if sp["Pin Name/Function"][:3] == "GND":
                        sp["Bank Number"] = "GND"
                    elif sp["Pin Name/Function"][:3] == "VCC":
                        sp["Bank Number"] = "PWR"
                    else:
                        sp["Bank Number"] = "NON"
                if symname != symbolname + "-" + footprint["Footprint"] + '-' + sp["Bank Number"]:      # new symbol
                    if symname != "":                                      # close previous symbol
                        if side == RIGHT_SIDE:
                            if pin_count < pin_max_left:
                                pin_count = pin_max_left
                        max_height[symnum] = pin_count
                        max_width[symnum] = symwidth + extendsymwidth / 2
                        symnum = symnum + 1
                    extendsymwidth = 0
                    pin_count = 0                                         # count number of pins in each symbol
                    side = LEFT_SIDE
                    symname = symbolname+"-" + footprint["Footprint"] + '-' + sp["Bank Number"]  # check for new symbol
                if (pin_count >= pin_max):
                    if side == RIGHT_SIDE:
                        if pin_count < pin_max_left:
                            pin_count = pin_max_left
                        max_height[symnum] = pin_count
                        max_width[symnum] = symwidth + extendsymwidth / 2
                        symnum = symnum + 1
                        pin_count = 0
                        pin_max_left = 0                                      # count number of pins in each symbol
                        side = LEFT_SIDE
                    else:
                        pin_max_left = pin_count
                        pin_count = 0
                        side = RIGHT_SIDE

                iname = ""      # put the symbol pin name together
                if len(sp["Bank Number"]) > 0:
                    if sp["Bank Number"] not in ["GND", "PWR"]:
                        iname = sp["Bank Number"]
                if len(sp["Pin Name/Function"]) > 0:
                    if len(iname) > 0:
                        iname = iname + '_'+sp["Pin Name/Function"]
                    else:
                        iname = sp["Pin Name/Function"]
                if len(sp["Index within I/O Bank"]) > 0:              # add IOBank Index
                    iname = iname + sp["Index within I/O Bank"]
                if len(sp["Optional Function(s)"]) > 0:
                    if len(iname) > 0:
                        iname = iname + '_'+sp["Optional Function(s)"]
                    else:
                        iname = sp["Optional Function(s)"]
                if len(sp["Dedicated Tx/Rx Channel SERDES"]) > 0:
                    if len(iname) > 0:
                        iname = iname + '_'+sp["Dedicated Tx/Rx Channel SERDES"]
                    else:
                        iname = sp["Dedicated Tx/Rx Channel SERDES"]

                iname = iname.replace(",", "_")             # remove ","

                if sp["Bank Number"] in ["GND", "PWR"]:
                    if pin_count > 0:
                        if previous_pin_name != iname:           # add a space in new power pins
                            pin_count = pin_count + 1

                if len(iname) > MAX_PIN_NAME_LENGTH:
                    iname, aname = Altera_Alt_pin_Functions(sp["Bank Number"] + '_' + sp["Pin Name/Function"] +
                                                            sp["Index within I/O Bank"], sp["Optional Function(s)"] +
                                                            ',' + sp["Dedicated Tx/Rx Channel SERDES"])

                if len(iname) > (symwidth-250)*2/font_width:   # check the right coordinate of the rectangle
                    if len(iname)*font_width-(symwidth-250)*2 > extendsymwidth:
                        extendsymwidth = len(iname)*font_width-(symwidth-250)*2
                        extendsymwidth = (int(extendsymwidth / 200)+1)*200

                previous_pin_name = iname
                pin_count = pin_count+1
                previous_bank_name = sp["Bank Number"]
            if side == RIGHT_SIDE:
                if pin_count < pin_max_left:
                    pin_count = pin_max_left
            max_height[symnum] = pin_count
            max_width[symnum] = symwidth + extendsymwidth / 2

# run again to generate the symbol
            symname = ""
            pin_count = 0
            symnum = 1
            rotation = 0
            previous_pin_name = ""
            previous_bank_name = ""          # store the previous bank name
            line_number = 2
            y_offset = math.ceil(max_height[symnum] / 2) - 1   # y offset for center symbols
            if max_height[symnum] % 2:
                y_adjust = 1
            else:
                y_adjust = 2
            for sp in sympins:
                # pprint(sp)
                line_number = line_number + 1
                if sp["Pin Name/Function"] == "DNU" or sp["Pin Name/Function"] == "NC":
                    continue
                if sp["Bank Number"] == "":
                    if sp["Pin Name/Function"][:3] == "GND":
                        sp["Bank Number"] = "GND"
                    elif sp["Pin Name/Function"][:3] == "VCC":
                        sp["Bank Number"] = "PWR"
                    else:
                        sp["Bank Number"] = "NON"
                        print("    [", line_number, "] ERROR: Bank Number not specified, using NON")
                if symname != symbolname + "-" + footprint["Footprint"] + '-' + sp["Bank Number"]:      # new symbol
                    if symname != "":                                      # close previous symbol
                        print("    Unit: ", symname, symnum, pin_count, max_height[symnum])
                        new_symbol.texts.append(Text("Unit: " + int2alp(symnum) + " IOBANK " + previous_bank_name,
                                                mil_to_mm(-symwidth + 250),
                                                mil_to_mm(100 * y_offset + 150),
                                                0, TextEffect(1.27, 1.27, h_justify="left") , unit=symnum))
                        new_symbol.unit_names[symnum] = int2alp(symnum) + "_" + previous_bank_name
                        # unit_names[symnum] =int2alp(symnum)+"_"+previous_bank_name
                        new_symbol.rectangles.append(Rectangle(mil_to_mm(-symwidth + 250),
                                                     mil_to_mm(100 * (y_offset + 1)),
                                                     mil_to_mm(symwidth - 250),
                                                     mil_to_mm(-100 * (y_offset + y_adjust)),
                                                     stroke_width=mil_to_mm(10), unit=symnum))
                        symnum = symnum + 1
                        y_offset = math.ceil(max_height[symnum] / 2) - 1    # y offset for center symbols
                        if max_height[symnum] % 2:
                            y_adjust = 1
                        else:
                            y_adjust = 2
                        rotation = 0
                    pin_count = 0                                         # count number of pins in each symbol
                    side = LEFT_SIDE
                    symname = symbolname+"-" + footprint["Footprint"] + '-' + sp["Bank Number"]  # check for new symbol
                if (pin_count >= pin_max):
                    if side == RIGHT_SIDE:
                        print("    Unit: ", symname, symnum, pin_count, max_height[symnum])
                        new_symbol.texts.append(Text("Unit: " + int2alp(symnum) + " IOBANK " + previous_bank_name,
                                                mil_to_mm(-symwidth + 250),
                                                mil_to_mm(100 * y_offset + 150),
                                                0, TextEffect(1.27, 1.27, h_justify="left"), unit=symnum))
                        new_symbol.unit_names[symnum] = int2alp(symnum) + "_"+previous_bank_name
                        # unit_names[symnum] =int2alp(symnum)+"_"+previous_bank_name
                        new_symbol.rectangles.append(Rectangle(mil_to_mm(-symwidth + 250),
                                                     mil_to_mm(100 * (y_offset + 1)),
                                                     mil_to_mm(symwidth - 250),
                                                     mil_to_mm(-100 * (y_offset + y_adjust)),
                                                     stroke_width=mil_to_mm(10), unit=symnum))
                        symnum = symnum + 1
                        y_offset = math.ceil(max_height[symnum] / 2) - 1    # y offset for center symbols
                        if max_height[symnum] % 2:
                            y_adjust = 1
                        else:
                            y_adjust = 2
                        pin_count = 0
                        pin_max_left = 0                                      # count number of pins in each symbol
                        side = LEFT_SIDE
                        rotation = 0
                    else:
                        pin_max_left = pin_count
                        pin_count = 0
                        side = RIGHT_SIDE
                        rotation = 180

                symwidth = max_width[symnum]    # put the symbol pin name together
                iname = ""
                if len(sp["Bank Number"]) > 0:
                    if sp["Bank Number"] not in ["GND", "PWR"]:
                        iname = sp["Bank Number"]
                if len(sp["Pin Name/Function"]) > 0:
                    if len(iname) > 0:
                        iname = iname + '_'+sp["Pin Name/Function"]
                    else:
                        iname = sp["Pin Name/Function"]
                if len(sp["Index within I/O Bank"]) > 0:              # add IOBank Index
                    iname = iname + sp["Index within I/O Bank"]
                if len(sp["Optional Function(s)"]) > 0:
                    if len(iname) > 0:
                        iname = iname + '_'+sp["Optional Function(s)"]
                    else:
                        iname = sp["Optional Function(s)"]
                if len(sp["Dedicated Tx/Rx Channel SERDES"]) > 0:
                    if len(iname) > 0:
                        iname = iname + '_'+sp["Dedicated Tx/Rx Channel SERDES"]
                    else:
                        iname = sp["Dedicated Tx/Rx Channel SERDES"]

                iname = iname.replace(",", "_")             # remove ","

                if sp["Bank Number"] in ["GND", "PWR"]:
                    if pin_count > 0:
                        if previous_pin_name != iname:           # add a space in new power pins
                            pin_count = pin_count + 1
                if is_pin_type_available:
                    if sp["Pin type"] not in CSV_Pin_type:
                        print("[", line_number, "] : Kicad type not found ", sp["Pin type"])
                        print("  ", iname, sp[Pad_Number])
                        continue
                    et = CSV_Pin_type.index(sp["Pin type"])   # look for the Kicad pin type
                else:
                    if sp["Bank Number"] in ["GND", "PWR"]:
                        et = CSV_Pin_type.index("pwr")   # look for the Kicad pin type
                    else:
                        et = CSV_Pin_type.index("io")   # look for the Kicad pin type
                ishape = "line"
                if len(sp["Pin Name/Function"]) > 0:
                    if sp["Pin Name/Function"][0] == "n":       # look for the symbol shape
                        ishape = "inverted"
                aname = None
                if len(iname) > MAX_PIN_NAME_LENGTH:
                    iname, aname = Altera_Alt_pin_Functions(sp["Bank Number"] + '_' + sp["Pin Name/Function"] +
                                                            sp["Index within I/O Bank"], sp["Optional Function(s)"] +
                                                            ',' + sp["Dedicated Tx/Rx Channel SERDES"])
                    new_symbol.pins.append(Pin(number=sp[Pad_Number],
                                           name=iname,
                                           etype=Pin_Property[et],
                                           posx=mil_to_mm(symwidth*side),
                                           posy=mil_to_mm(100*(y_offset-pin_count)),
                                           shape=ishape,
                                           rotation=rotation,
                                           unit=symnum,
                                           length=mil_to_mm(250),
                                           altfuncs=aname))
                else:
                    new_symbol.pins.append(Pin(number=sp[Pad_Number],
                                           name=iname,
                                           etype=Pin_Property[et],
                                           posx=mil_to_mm(symwidth*side),
                                           posy=mil_to_mm(100*(y_offset-pin_count)),
                                           shape=ishape,
                                           rotation=rotation,
                                           unit=symnum,
                                           length=mil_to_mm(250)))
                previous_pin_name = iname
                pin_count = pin_count+1
                previous_bank_name = sp["Bank Number"]

            print("    Unit: ", symname, symnum, pin_count, max_height[symnum])
            new_symbol.texts.append(Text("Unit: " + int2alp(symnum) + " IOBANK " + previous_bank_name,
                                    mil_to_mm(-symwidth + 250), mil_to_mm(100 * y_offset + 150), 0,
                                    TextEffect(1.27, 1.27, h_justify="left"), unit=symnum))
            new_symbol.unit_names[symnum] = int2alp(symnum) + "_" + previous_bank_name
            new_symbol.rectangles.append(Rectangle(mil_to_mm(-symwidth + 250), mil_to_mm(100 * (y_offset + 1)),
                                         mil_to_mm(symwidth - 250), mil_to_mm(-100 * (y_offset + y_adjust)),
                                         stroke_width=mil_to_mm(10), unit=symnum))
            new_symbol.unit_count = symnum
print("Writing Library file...")
lib.write()
