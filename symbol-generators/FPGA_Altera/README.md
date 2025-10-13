# KiCad FPGA Altera Symbol and Footprint Generator

## Warranty

The KiCad libraries are provided in the hope that they will be useful, but are provided without warranty of any kind, express or implied.

The KiCad libraries are compiled by the KiCad community - if you find an error in the library data, please help the community and contribute a fix!


# Symbol Generator


This repository contains a a Symbol Generator that automatically generates symbols of the Altera Pinout files. 

it is build on the following Excel files:
* FPGA_Altera_Family.xls
* Altera_Family_Symbol_Files folder
	contains all the xls pinout files downloaded from altera.com - no need for any changes!!

The FPGA_Altera_Family.xls files contains the follwog information: 
* Symbol file	name of the device - corresponding to the respective XLS file in the Symbol_files folder
* link to the datasheet
* Link to the pinout file
* and a description of the device in Column G

This file has to be generated manually to collect all the necessary information. 

## tested device families

The current version is tested with Aglex 3C, Agilex 5D and Agilex 5E

## tool flow

to run the code the respective file names has to be modified in the python code:
Symbol_path       = "Agilex_3C_Symbol_Files/"
libname           = "FPGA_Altera_Agilex_3C"

python .\FPGA_Altera_Symbols.py

Will be changed in the future to automatically execute the generator on all the available xls files. 


# Footprint Generator


This repository contains a Footprint Generator that automatically generates Footprint of the Altera Pinlocation files. 

it is build on the following Excel files:
* FPGA_Altera_Agilex_Footprint.xls
* AlteraPackage_File folder
	contains all the xls Ball location iles downloaded from altera.com - which have to be adapted

The FPGA_Altera_Footprint.xls file contains the follwog information: 
- Footprint name
- Footprint file name- Excel file in the Altera_Package_Files folder
- link to the Package Coordinates file on altera.com
- link to the Package Drawing files on altera.com

The Ball Coordinate Files can be downloaded from Altera.com and has to be modified:
* Top View - XY Sheet
	Add the Columns Pad Diameter and Mask Diameter and enter the diameter for each line accordingly to the mechanical drawings
* Mechanics - add the Sheet Mechanics 
	enter the required drawings accordingly to the Package Drawings

## tested device families

The current version is tested with Aglex 3C, Agilex 5D and Agilex 5E

## tool flow

python .\FPGA_Altera_Footprints.py
