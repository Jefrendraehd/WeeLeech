import os
import sys


# ************************** list builder ***********************

def ListBuild(base_name, the_chan):
	if not the_chan:
		print("Channel name is required")
		return 2

	list_name = base_name if base_name.endswith(".lst") else base_name + ".lst"
	base_stem = base_name[:-4] if base_name.endswith(".lst") else base_name

	if not os.path.isfile(list_name):
		print("%s was not found" % list_name)
		return 3

	allowed_exts = (
		".pdf", ".zip", ".rar", ".epub", ".mobi",
		".7z", ".azw3", ".cbr", ".cbz", ".mp4", ".mp3", ".flac"
	)

	with open(list_name, "r", encoding="utf-8", errors="ignore") as incoming:
		the_data = incoming.readlines()

	clean_data = []
	for line in the_data:
		line = line.strip()
		if not line.startswith("!"):
			continue
		if "::INFO::" in line:
			line = line[:line.find("::INFO::")].strip()
		if line.lower().endswith(allowed_exts):
			clean_data.append(line)

	out_name = base_stem + "_clean.lst"
	with open(out_name, "w", encoding="utf-8") as outgoing:
		outgoing.write(the_chan.strip() + "\n")
		for entry in clean_data:
			outgoing.write(entry + "\n")

	print("%d records processed." % len(clean_data))
	return 0


def main():
	if len(sys.argv) == 3:
		base_name = sys.argv[1]
		the_chan = sys.argv[2]
		return ListBuild(base_name, the_chan)
	else:
		print("Input problems")
		print(sys.argv)
		return 1


if __name__ == "__main__":
	sys.exit(main())
