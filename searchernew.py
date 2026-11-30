import os
import re
import sys
import json


# ****************** list search routines *********************

def _sanitize_filename(name):
	cleaned = re.sub(r'[\\/*?:"<>|]', "_", name.strip())
	return cleaned or "search_output"


def ListSearch(the_list, searchterm):
	allowed_exts = (
		".pdf", ".zip", ".rar", ".epub", ".mobi",
		".7z", ".azw3", ".cbr", ".cbz", ".mp4", ".mp3", ".flac"
	)

	if the_list.lower() == "all":
		target_files = sorted(f for f in os.listdir(".") if f.endswith("_clean.lst"))
		if not target_files:
			return 30  # List Not Found
	else:
		list_to_search = the_list if the_list.endswith("_clean.lst") else the_list + "_clean.lst"
		if not os.path.isfile(list_to_search):
			return 30  # List Not Found
		target_files = [list_to_search]

	chk_counter = 0
	add_counter = 0
	outlist = []
	target_term = searchterm.lower().strip()

	for filepath in target_files:
		with open(filepath, "r", encoding="utf-8", errors="ignore") as incoming:
			the_data = incoming.readlines()

		if not the_data:
			continue

		serv_chan = the_data.pop(0).strip()
		for line in the_data:
			chk_counter += 1
			if "::INFO::" in line:
				line = line[:line.find("::INFO::")]
			cleaned_line = line.strip()
			if cleaned_line.lower().endswith(allowed_exts):
				if target_term in cleaned_line.lower():
					add_counter += 1
					outlist.append([serv_chan, cleaned_line])

	if not outlist:
		return 20  # No Entries Found

	descrip = "Searchterm: %s - %d records checked - %d entries found" % (searchterm, chk_counter, add_counter)

	# Write search.results in [descrip, outlist] format for WeeLeech's ListSearch_cb
	with open("search.results", "w", encoding="utf-8") as results_file:
		json.dump([descrip, outlist], results_file)

	# Also save a standalone .req file for /wl open or /wl merge
	out_name = _sanitize_filename(searchterm.replace(" ", "_")) + ".req"
	with open(out_name, "w", encoding="utf-8") as outfile:
		json.dump(outlist, outfile)

	print(descrip)
	return 0


def main():
	if len(sys.argv) == 3:
		the_list = sys.argv
		searchterm = sys.argv.replace("_", " ")
		return ListSearch(the_list, searchterm)
	return 10  # Improper Argument Count


if __name__ == "__main__":
	sys.exit(main())
