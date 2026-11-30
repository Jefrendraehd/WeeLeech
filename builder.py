import os
import sys
import json


#**************************list builder***********************

def ListBuild(base_name, the_chan):
	rvalue = 0
	if the_chan == None:
		rvalue = 2
		print("Channel name is required")
		return rvalue
	list_name = base_name + ".lst"
	totalsize = item_count = 0
	the_data = clean_data = []
	allowed_exts = [".pdf", ".zip", ".rar", ".epub", ".mobi", ".7z", ".azw3", "cbr", "cbz", ".mp4",
					".mp3", ".flac"]
	#read file into list
	if os.path.isfile(list_name):
		with open(list_name, "r", encoding="utf-8", errors="ignore") as incoming:
			the_data = incoming.readlines()
		incoming.close()
	else:
		rvalue = 3
		print("%s was not found" %(list_name))
		return rvalue
	for line in the_data:           #get rid of everything except request lines
		if line.startswith("!"):              # only request lines
			if '::INFO::' in line:
				line = line[:line.find('::INFO::')]
			for entry in allowed_exts:
				if line.lower().strip().endswith(entry):
					clean_data.append(line.strip())
	out_name = base_name + "_clean.lst"
	with open(out_name, 'w') as outgoing:
		outgoing.write(the_chan + '\n')
		for entry in clean_data:
			outgoing.write(entry + '\n')
		outgoing.close()
	print("%s records processed." %(len(clean_data)))
	return rvalue


def main(): 
	rvalue = 0
	if len(sys.argv) == 3:
		base_name = sys.argv[1]
		the_chan = sys.argv[2]
		rvalue = ListBuild(base_name, the_chan)
	else:
		rvalue = 1
		print("Usage: python -m builder filelist ircserver.#channel")
		print("       filelist is downloaded from fileserver")
		print("       unarchive and rename to <fileservernick>.lst")
	return rvalue

if __name__ == "__main__":
	rvalue = main()
	sys.exit(rvalue)




