# KiCad FPGA Altera Symbol Generator

# Warranty

The KiCad libraries are provided in the hope that they will be useful, but are provided without warranty of any kind, express or implied.

The KiCad libraries are compiled by the KiCad community - if you find an error in the library data, please help the community and contribute a fix!

# Setup

This repository contains a a Symbol Generator that automatically generates symbols of the Altera Pinout files. 

it is build on the following Excel files:
- FPGA_Altera_Family.xls
- Altera_Family_Symbol_Files folder
	contains all the xls pinout files downloaded from altera.com - no need for any changes!!

The FPGA_Altera_Family.xls files contains the follwog information: 
- Symbol file	name of the device - corresponding to the respective XLS file in the Symbol_files folder
- link to the datasheet
- Link to the pinout file
- and a description of the device in Column G

This file has to be generated manually to collect all the necessary information. 

#tested device families

The current version is tested with Aglex 3C, Agilex 5D and Agilex 5E

#tool flow

to run the code the respective file names has to be modified in the python code:
Symbol_path       = "Agilex_3C_Symbol_Files/"
libname           = "FPGA_Altera_Agilex_3C"

Will be changed in the future to automatically execute the generator on all the available xls files. 
