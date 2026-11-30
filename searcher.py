import os
import sys
import json



#******************list search routines*********************

def ListSearch(the_list, searchterm):
	rvalue = 0
	add_counter = chk_counter = 0
	list_to_search = the_list + "_clean.lst"
	allowed_exts = [".pdf", ".zip", ".rar", ".epub", ".mobi", ".7z", ".mp4"]
	outlist = []

	if os.path.isfile(list_to_search):
		addcounter = chkcounter = 0
		with open(list_to_search, 'r') as incoming:
			the_data = incoming.readlines()
		incoming.close()
		serv_chan = the_data.pop(0)
		for line in the_data:
			chkcounter += 1
			if '::INFO::' in line:
				line = line[:line.find('::INFO::')]
			for entry in allowed_exts:
				if line.lower().strip().endswith(entry):
					if searchterm.lower().strip() in line.lower().strip():
						addcounter += 1
						outlist.append([serv_chan.strip(), line.strip()])
		if outlist:
			descrip = "Searchterm: %s - %d records checked - %d entries found" %(searchterm,chkcounter,addcounter)
			searchterm = searchterm.replace(" ","_")
			out_name = searchterm + ".req"
			with open(out_name, 'w') as outfile:
				json.dump(outlist, outfile)
			print(descrip)
		else:
			rvalue = 20
			print("No Entries Found")
	else:
		rvalue = 30
		print("List Not Found")
	return rvalue

def main():
	rvalue = 0
	if len(sys.argv) == 3:
		the_list = sys.argv[1]
		searchterm = sys.argv[2]
		searchterm = searchterm.replace("_"," ")
		rvalue = ListSearch(the_list, searchterm)
	else:
		rvalue = 10
		print("Usage: python -m searcher library searchterm")
		print("       library is usually the fileserver nick")
		print("       and is created with the builder utility")
		print(" ")
		print("       spaces in searchterm should be replaced with _")
		print("       the script will change it back")
	return rvalue

if __name__ == "__main__":
	rvalue = main()
#	print(rvalue)
	sys.exit(rvalue)

