import os
import sys
import json
import weechat

SCRIPT_NAME = "WeeLeech"
SCRIPT_AUTHOR = "JefrenDraehd"
SCRIPT_VERSION = "1.0"
SCRIPT_LICENSE = "GPL3"
SCRIPT_DESC = "DCC downloading utility"

COMM_CMD = "wl"
COMM_DESC = "DCC downloading utility"
COMM_ARGS = "[add [command] | del [index] | open [list] | merge [list] | list | clearstack | req | limit]"
COMM_COMPL = (
	"add|del|delblock|saveblock|sb|dupes|list|limit|clearstack|req|open|merge|save|"
	"autoreq|auto|files|listlists|ll|startpos|resetq|cycle|recycle|find|notfind|unfind|"
	"findoff|showfind|sf|viewfind|vf|savefind|fixhist|chkhist|chknick|waitfor|store|"
	"storelist|sl|unstore|us|storepaste|sp|storeclear|sc|import|export|listbuild|lb|"
	"listsearch|ls|delay|strip|nostrip|review|status|stat|sort"
)

CHAN = 0
CMND = 1
auto_request = 0
auto_req_pos = 0
auto_req_timer = 15
verbose = False

Request_Stack = []
cmdlist_is_empty = True
stack_is_empty = True
buffer_name = "WeeLeech"

basepath = weechat.info_get("weechat_data_dir", "") or os.path.expanduser("~/.local/share/weechat")
leechdir = os.path.join(basepath, "python", "weeleech", "weeleechdata")
stack_file = os.path.join(leechdir, "weeleech.req")
stack_store_file = os.path.join(leechdir, "weeleech.str")
history_file = os.path.join(leechdir, "weeleech.hst")
fixed_hist_file = os.path.join(leechdir, "weeleech.hst.fix")
find_list_file = os.path.join(leechdir, "findlist.lst")

format_list = ["(epub)", "(mobi)", "(lit)", "(pdb)", "(pdf)", "(retail)"]
extension_list = [".epub", ".mobi", ".lit", ".pdb", ".pdf", ".zip", ".rar", ".7z", ".azw3", ".cbr", ".cbz"]


def _colorize(color_name, a_string, bg_color=None):
	color_spec = f"{color_name},{bg_color}" if bg_color else color_name
	return f"{weechat.color(color_spec)}{a_string}{weechat.color('chat')}"


def green(a_string, bg_color=None): return _colorize("green", a_string, bg_color)
def lgreen(a_string, bg_color=None): return _colorize("lightgreen", a_string, bg_color)
def blue(a_string, bg_color=None): return _colorize("blue", a_string, bg_color)
def lblue(a_string, bg_color=None): return _colorize("lightblue", a_string, bg_color)
def cyan(a_string, bg_color=None): return _colorize("cyan", a_string, bg_color)
def lcyan(a_string, bg_color=None): return _colorize("lightcyan", a_string, bg_color)
def yellow(a_string, bg_color=None): return _colorize("yellow", a_string, bg_color)
def magenta(a_string, bg_color=None): return _colorize("magenta", a_string, bg_color)
def lmagenta(a_string, bg_color=None): return _colorize("lmagenta", a_string, bg_color)
def white(a_string, bg_color=None): return _colorize("white", a_string, bg_color)
def brown(a_string, bg_color=None): return _colorize("brown", a_string, bg_color)
def red(a_string, bg_color=None): return _colorize("red", a_string, bg_color)
def lred(a_string, bg_color=None): return _colorize("lightred", a_string, bg_color)


class clr:
	def __init__(self):
		self.palette = {}

	def green(self, a_string, bg_color=None): return green(a_string, bg_color)
	def lgreen(self, a_string, bg_color=None): return lgreen(a_string, bg_color)
	def blue(self, a_string, bg_color=None): return blue(a_string, bg_color)
	def lblue(self, a_string, bg_color=None): return lblue(a_string, bg_color)
	def cyan(self, a_string, bg_color=None): return cyan(a_string, bg_color)
	def lcyan(self, a_string, bg_color=None): return lcyan(a_string, bg_color)
	def yellow(self, a_string, bg_color=None): return yellow(a_string, bg_color)
	def magenta(self, a_string, bg_color=None): return magenta(a_string, bg_color)
	def lmagenta(self, a_string, bg_color=None): return lmagenta(a_string, bg_color)
	def white(self, a_string, bg_color=None): return white(a_string, bg_color)
	def brown(self, a_string, bg_color=None): return brown(a_string, bg_color)
	def red(self, a_string, bg_color=None): return red(a_string, bg_color)
	def lred(self, a_string, bg_color=None): return lred(a_string, bg_color)
    
class Stack:
	def __init__(self):
		self.req_stack = []			# [ [channel, command], ... ]
		self.req_stack_filename = stack_file
		self.req_stack_store = []	# same format as req_stack
		self.find_list = []			# list of integer indices in req_stack
		self.find_list_processing = True
		self.find_term = ""			# Findlist searchterm used in Status() and ShowFindList()
		self.find_list_bypass = False
		self.current_stack_name = ""
		self.current_request_file = "weeleech.req"
		self.entry = []				# [channel, command]
		self.buffer_name = buffer_name
		self.file_in_process = []	# same format as req_stack (one entry only)
		self.history = []
		self.check_history = True
		self.check_nick = True
		self.auto_request = False
		self.auto_req_timer = 15
		self.start_pos = 0
		self.list_limit = 25
		self.list_limit_toggle = True
		self.save_counter = 0
		self.save_timer = 10
		self.re_view = False		# re-list stack after some operations
		self.crap_counter = 0
		self.wait_for = []			# [nick, channel]

		if not FindBuffer(self.buffer_name):
			OpenBuffer(self.buffer_name)

		self.OpenRequestFile()
		self.LoadStore()
		self.LoadHistory()
		self.Status()

	def _reset_view_state(self):
		self.find_list = []
		self.find_term = ""
		self.start_pos = 0
		self.list_limit = 25
		self.list_limit_toggle = True

	def _load_json_safe(self, filepath):
		try:
			with open(filepath, "r", encoding="utf-8") as infile:
				return json.load(infile)
		except (json.JSONDecodeError, OSError) as err:
			SayToBuffer(red(f"WeeLeech: Error reading {os.path.basename(filepath)}: {err}"))
			return []

	def SaveStack(self):
		if self.req_stack:
			SayToBuffer(blue("Saving %d entries" % len(self.req_stack)))
		else:
			SayToBuffer(blue("Saving empty command stack."))
		with open(self.req_stack_filename, "w", encoding="utf-8") as outfile:
			json.dump(self.req_stack, outfile)

	def OpenRequestFile(self, filename="weeleech.req"):
		global cmdlist_is_empty, stack_is_empty

		if not filename.endswith(".req"):
			filename += ".req"
		the_filename = os.path.join(leechdir, filename)

		if self.req_stack:
			self.SaveStack()

		self.current_request_file = filename
		self.req_stack_filename = the_filename
		self._reset_view_state()

		if os.path.isfile(the_filename):
			new_stack = self._load_json_safe(the_filename)
			self.req_stack = self.CleanList(new_stack)
			self.CheckForDupes()
			SayToBuffer("WeeLeech: Loaded %d entries." % len(self.req_stack))
			is_empty = len(self.req_stack) == 0
			cmdlist_is_empty = is_empty
			stack_is_empty = is_empty
		else:
			self.req_stack = []
			cmdlist_is_empty = True
			stack_is_empty = True
			SayToBuffer(f"{filename} is currently empty.")

	def MergeReqFiles(self, filename):
		global cmdlist_is_empty, stack_is_empty

		if not filename:
			return
		if not filename.endswith(".req"):
			filename += ".req"
		the_filename = os.path.join(leechdir, filename)

		if os.path.isfile(the_filename):
			new_stack = self._load_json_safe(the_filename)
			os.remove(the_filename)
			new_stack = self.CleanList(new_stack)
			self.req_stack += new_stack
			self.CheckForDupes()
			SayToBuffer("WeeLeech: Merged %d entries." % len(new_stack))
			is_empty = len(self.req_stack) == 0
			cmdlist_is_empty = is_empty
			stack_is_empty = is_empty
			self._reset_view_state()
		else:
			SayToBuffer("Stack file not found.")

	def SaveStore(self):
		if self.req_stack_store:
			SayToBuffer("Saving %d stored entries" % len(self.req_stack_store))
		else:
			SayToBuffer("Saving empty storage stack.")
		with open(stack_store_file, "w", encoding="utf-8") as outfile:
			json.dump(self.req_stack_store, outfile)

	def CleanList(self, the_list):
		return [entry for entry in the_list if entry]

	def LoadStore(self):
		if os.path.isfile(stack_store_file):
			self.req_stack_store = self.CleanList(self._load_json_safe(stack_store_file))

	def LoadStack(self):
		global cmdlist_is_empty, stack_is_empty
		if os.path.isfile(stack_file):
			self.req_stack = self.CleanList(self._load_json_safe(stack_file))
			is_empty = len(self.req_stack) == 0
			cmdlist_is_empty = is_empty
			stack_is_empty = is_empty
		else:
			SayToBuffer("No Stack file found.")
			self.current_stack_name = "Default"
			cmdlist_is_empty = True
			stack_is_empty = True

	def LoadHistory(self):
		if os.path.isfile(history_file):
			in_list = self._load_json_safe(history_file)
			self.history = list(dict.fromkeys(in_list))

	def SaveHistory(self):
		with open(history_file, "w", encoding="utf-8") as outfile:
			json.dump(self.history, outfile)

	def FixHistory(self):
		self.history = list(dict.fromkeys(item.replace("_", " ").strip() for item in self.history if item))
		self.SaveHistory()
		SayToBuffer("History: Converted underscores to spaces (%d entries)." % len(self.history))

	def SetStart(self, startpos):
		if 0 <= startpos < len(self.req_stack):
			self.start_pos = startpos
			SayToBuffer("Start position set to %d" % startpos)
		else:
			SayToBuffer("Start position not set to %d. Out of range." % startpos)

	def CheckForDupes(self):
		self.req_stack = [list(t) for t in dict.fromkeys(tuple(sub) for sub in self.req_stack)]

	def NormalizeTitle(self, title):
		cleaned = self.RemoveExtension(title)
		cleaned = self.RemoveFormatTags(cleaned)
		return " ".join(cleaned.lower().split())

	def StackSearch(self, search_term):
		target = self.NormalizeTitle(self.RemoveRequestCommand(search_term))
		for entry in self.req_stack:
			book_title = self.NormalizeTitle(self.RemoveRequestCommand(entry[CMND]))
			if target == book_title:
				return True
		return False

	def RemoveRequestCommand(self, book_entry):
		parts = book_entry.split()
		return " ".join(parts[1:]) if len(parts) > 1 else book_entry

	def HistorySearch(self, search_term):
		target = self.NormalizeTitle(search_term)
		for entry in self.history:
			if target == self.NormalizeTitle(entry):
				return True
		return False

	def ExtractAuthorTitle(self, the_book):
		pass

	def RemoveExtension(self, the_filename):
		rvalue = the_filename.strip()
		for ext in extension_list:
			if rvalue.lower().endswith(ext.lower()):
				rvalue = rvalue[:-len(ext)]
				break
		return rvalue.strip()

	def RemoveFormatTags(self, book_title):
		rvalue = book_title
		for tag in format_list:
			idx = rvalue.lower().find(tag.lower())
			while idx != -1:
				rvalue = rvalue[:idx] + rvalue[idx + len(tag):]
				idx = rvalue.lower().find(tag.lower())
		return " ".join(rvalue.split())

	def UpdateHistory(self, file_name):
		file_name = file_name.replace("_", " ").strip()
		if file_name and not self.HistorySearch(file_name):
			self.history.append(file_name)
			self.SaveHistory()

	def StripGarbage(self, line_to_strip):
		return_line = line_to_strip
		if "::INFO::" in line_to_strip:
			to_pos = line_to_strip.find("::INFO::")
			return_line = line_to_strip[:to_pos]
		return return_line.strip()

	def SetNickCheck(self):
		self.check_nick = not self.check_nick
		state = "enabled" if self.check_nick else "disabled"
		SayToBuffer(f"Nick check {state}.")

	def SetHistCheck(self):
		self.check_history = not self.check_history
		state = "enabled" if self.check_history else "disabled"
		SayToBuffer(f"History check {state}.")

	def AddRequest(self, rqst):
		rqst[CMND] = self.StripGarbage(rqst[CMND])
		if self.StackSearch(rqst[CMND]):
			SayToBuffer("%s: %s is already in the Stack. Rejected." % (red("AddRequest"), rqst[CMND]))
			return False
		if self.check_history:
			if self.HistorySearch(self.RemoveRequestCommand(rqst[CMND])):
				SayToBuffer("%s: %s is already in the History. Rejected." % (red("AddRequest"), rqst[CMND]))
				return False
		self.req_stack.append(rqst)
		SayToBuffer("%s: Added %s to request list." % (green("AddRequest"), rqst[CMND]))
		return True

	def DelRequest(self, stack_pos):
		if stack_pos is None or stack_pos == "":
			stack_pos = str(self.start_pos)
		else:
			stack_pos = str(stack_pos).strip()

		if "-" in stack_pos and not stack_pos.startswith("-"):
			SayToBuffer("DelRequest: Block mode detected.")
			self.DeleteBlock(stack_pos)
			return

		try:
			idx = int(stack_pos)
		except ValueError:
			SayToBuffer(red(f"DelRequest: Invalid index '{stack_pos}'."))
			return

		if not (0 <= idx < len(self.req_stack)):
			SayToBuffer("DelRequest: Entry out of range.")
			return

		junk = self.req_stack.pop(idx)
		if junk[CMND].startswith("!"):
			self.UpdateHistory(self.RemoveRequestCommand(junk[CMND]))
		else:
			self.UpdateHistory(junk[CMND])
		SayToBuffer("WeeLeech: Removed to History : %s" % junk[CMND])
		if self.re_view:
			self.ViewStack()

	def DeleteBlock(self, block):
		if "-" not in block:
			SayToBuffer("WeeLeech: Block malformed")
			return
		parts = block.split("-")
		if len(parts) != 2:
			SayToBuffer("WeeLeech: Block malformed")
			return
		try:
			start = int(parts[0])
			end = int(parts[1])
		except ValueError:
			SayToBuffer(red("WeeLeech: Block indices must be numbers."))
			return

		if start < 0 or end >= len(self.req_stack) or start > end:
			SayToBuffer("WeeLeech: Block range out of bounds.")
			return

		the_target = (end - start) + 1
		for _ in range(the_target):
			junk = self.req_stack.pop(start)
			SayToBuffer("WeeLeech: Removed: %s" % junk[CMND])
		if self.re_view:
			self.ViewStack()

	def DelStore(self, stack_pos=0):
		if not (0 <= stack_pos < len(self.req_stack_store)):
			return None
		junk = self.req_stack_store.pop(stack_pos)
		if junk[CMND].startswith("!"):
			self.UpdateHistory(self.RemoveRequestCommand(junk[CMND]))
		else:
			self.UpdateHistory(junk[CMND])
		return junk

	def UnStoreAll(self):
		self.req_stack.extend(self.req_stack_store)
		self.req_stack_store = []
		self.SaveStore()
		SayToBuffer("WeeLeech: Storage cleared to request stack")

	def SortStack(self):
		SayToBuffer("Sorting request stack.")
		self.req_stack.sort(key=lambda entry: entry[CMND].lower())
		if self.re_view:
			self.ViewStack()

	def ViewStack(self):
		if not self.req_stack:
			SayToBuffer("Request stack empty.")
			return
		end_pos = (self.start_pos + self.list_limit) if self.list_limit_toggle else len(self.req_stack)
		for counter in range(self.start_pos, min(end_pos, len(self.req_stack))):
			entry = self.req_stack[counter]
			SayToBuffer(f"{counter}. {entry[CMND]} :: {entry[CHAN]}")
		remaining = len(self.req_stack) - end_pos
		if self.list_limit_toggle and remaining > 0:
			SayToBuffer(cyan(f"... {remaining} more entries remaining (start_pos: {self.start_pos}, limit: {self.list_limit})."))

	def ClearStack(self):
		self.req_stack = []
		self.start_pos = 0
		self.list_limit = 25
		SayToBuffer("Request stack cleared.")

	def StripExtension(self, the_ext):
		if not the_ext:
			return
		target_ext = the_ext.lower()
		count_old = len(self.req_stack)
		self.req_stack = [entry for entry in self.req_stack if not entry[CMND].lower().endswith(target_ext)]
		removed = count_old - len(self.req_stack)
		if self.re_view:
			self.ViewStack()
		SayToBuffer("%d entries removed." % removed)

	def StripTerm(self, searchterm):
		if isinstance(searchterm, list):
			searchterm = " ".join(searchterm)
		if not searchterm:
			return
		target = searchterm.lower()
		count_old = len(self.req_stack)
		self.req_stack = [entry for entry in self.req_stack if target not in entry[CMND].lower()]
		removed = count_old - len(self.req_stack)
		if self.re_view:
			self.ViewStack()
		SayToBuffer("%d entries removed." % removed)

	def NotStripTerm(self, searchterm):
		if isinstance(searchterm, list):
			searchterm = " ".join(searchterm)
		if not searchterm:
			return
		target = searchterm.lower()
		count_old = len(self.req_stack)
		self.req_stack = [entry for entry in self.req_stack if target in entry[CMND].lower()]
		removed = count_old - len(self.req_stack)
		if self.re_view:
			self.ViewStack()
		SayToBuffer("%d entries removed." % removed)

	def ReqCmnd(self, ndex=None):
		if ndex is None:
			ndex = self.start_pos
		if self.file_in_process:
			SayToBuffer("File already processing.")
			return
		if not self.req_stack:
			SayToBuffer("Request stack empty.")
			self.auto_request = False
			self.SaveStack()
			return
		if self.find_list and not self.find_list_bypass:
			ndex = self.find_list.pop()
		if not (0 <= ndex < len(self.req_stack)):
			SayToBuffer("Request stack limit = %d" % (len(self.req_stack) - 1))
			self.start_pos = 0
			self.auto_request = False
			self.SaveStack()
			return

		too_far = 20
		chan_data = self.req_stack[ndex][CHAN].replace(":", ".")
		cmnd_out = self.req_stack[ndex][CMND].strip()
		a_list = cmnd_out.split(" ")
		fileserver_nick = a_list[0][1:] if a_list[0].startswith(("!", "@")) else a_list[0]

		if self.check_nick:
			if not self.FileServerIsInChannel(chan_data, fileserver_nick):
				self.CycleReqList(ndex)
				if not self.auto_request:
					return
				self.crap_counter += 1
				if self.crap_counter < too_far:
					weechat.hook_timer(1000, 0, 1, "JunkFunction", "")
				return

		cmnd_chan = weechat.buffer_search("", chan_data)
		if not cmnd_chan:
			SayToBuffer(red(f"Channel buffer '{chan_data}' not found. Moving request to end."))
			self.CycleReqList(ndex)
			return

		self.crap_counter = 0
		weechat.command(cmnd_chan, cmnd_out)
		self.file_in_process = self.req_stack.pop(ndex)
		if self.save_counter >= self.save_timer:
			self.save_counter = 0
			self.SaveStack()
		else:
			self.save_counter += 1
		if self.auto_request:
			SayToBuffer("%s: %s" % (green("Requested"), cmnd_out))
		else:
			SayToBuffer("%s: %s" % (lred("Requested"), cmnd_out))

	def FileServerIsInChannel(self, chan_data, fileserver_nick):
		if fileserver_nick.lower() == "tnw-new":
			fileserver_nick = "TNW"
		if "." not in chan_data:
			SayToBuffer(red(f"Invalid channel format: {chan_data}"))
			return False
		server, channel = chan_data.rsplit(".", 1)
		nick_infolist = weechat.infolist_get("irc_nick", "", "%s,%s" % (server, channel))
		if not nick_infolist:
			SayToBuffer("fileserver %s is not in channel %s." % (fileserver_nick, channel))
			return False
		user_list = []
		while weechat.infolist_next(nick_infolist):
			a_user = weechat.infolist_string(nick_infolist, "name")
			user_list.append(a_user.lower())
		weechat.infolist_free(nick_infolist)

		if fileserver_nick.lower() in user_list:
			return True
		SayToBuffer("fileserver %s is not in channel %s." % (fileserver_nick, channel))
		return False

	def CycleReqList(self, ndex):
		holding = self.req_stack.pop(ndex)
		self.req_stack.append(holding)
		if self.find_list:
			self.find_list = [i - 1 if i > ndex else i for i in self.find_list]
		SayToBuffer("%s moved to end of request list." % holding[CMND])

	def ReCycleReq(self):
		if not self.file_in_process:
			SayToBuffer("No file currently in process.")
			return
		cmnd_out = self.file_in_process[CMND].strip()
		chan_name = self.file_in_process[CHAN].replace(":", ".")
		a_list = cmnd_out.split(" ")
		fileserver_nick = a_list[0][1:] if a_list[0].startswith(("!", "@")) else a_list[0]
		if self.check_nick:
			if not self.FileServerIsInChannel(chan_name, fileserver_nick):
				return
		cmnd_chan = weechat.buffer_search("", chan_name)
		if not cmnd_chan:
			SayToBuffer(red(f"Channel buffer '{chan_name}' not found."))
			return
		weechat.command(cmnd_chan, cmnd_out)
		SayToBuffer("Re-Requested: %s" % cmnd_out)

	def ReQueue(self):
		if self.file_in_process:
			self.req_stack_store.append(self.file_in_process)
			self.SaveStore()
			SayToBuffer("WeeLeech: " + self.file_in_process[CMND] + " moved to holding list.")
			self.file_in_process = []

	def Export(self, searchterm):
		if isinstance(searchterm, list):
			searchterm = " ".join(searchterm)
		if not searchterm:
			SayToBuffer("Export: No search term provided.")
			return []
		target = searchterm.lower()
		exported = []
		remaining = []
		for entry in self.req_stack:
			if target in entry[CMND].lower():
				exported.append(entry)
			else:
				remaining.append(entry)
		if exported:
			self.req_stack = remaining
			return exported
		SayToBuffer("Export: Nothing found")
		return []

	def FindInList(self, stuff_to_find):
		if isinstance(stuff_to_find, list):
			stuff_to_find = " ".join(stuff_to_find)
		stuff_to_find = stuff_to_find.lower().strip()
		self.find_term = stuff_to_find
		temp_list = [
			counter for counter, entry in enumerate(self.req_stack)
			if stuff_to_find in entry[CMND].lower()
		]
		if temp_list:
			self.find_list = temp_list
			self.ShowFindList()
		else:
			SayToBuffer("Nothing found")

	def NotFindInList(self, stuff_to_find):
		if isinstance(stuff_to_find, list):
			stuff_to_find = " ".join(stuff_to_find)
		stuff_to_find = stuff_to_find.lower().strip()
		self.find_term = f"!{stuff_to_find}"
		temp_list = [
			counter for counter, entry in enumerate(self.req_stack)
			if stuff_to_find not in entry[CMND].lower()
		]
		if temp_list:
			self.find_list = temp_list
			self.ShowFindList()
		else:
			SayToBuffer("Nothing found")

	def FindListClear(self):
		self.find_list = []
		self.find_term = ""

	def ShowFindList(self):
		SayToBuffer(yellow("Searchterm: ") + lgreen(self.find_term))
		for entry in self.find_list:
			tempvar = self.req_stack[entry]
			line = blue(str(entry)) + " - " + tempvar[CMND] + blue(" on ") + tempvar[CHAN]
			SayToBuffer(line)
		SayToBuffer(yellow("Searchterm: ") + lgreen(self.find_term))
		msg = yellow("Found: ") + lgreen(str(len(self.find_list))) + yellow(" items")
		SayToBuffer(msg)

	def ViewFindList(self):
		SayToBuffer("Currently unused.")

	def SaveFindList(self, filename):
		if not self.find_list:
			return
		if not filename:
			SayToBuffer("SaveFindList: Filename without extension must be supplied")
			return
		if not filename.endswith(".req"):
			filename += ".req"
		filepath = os.path.join(leechdir, filename)
		out_list = []
		for entry in reversed(self.find_list):
			out_list.append(self.req_stack.pop(entry))
		out_list.reverse()
		with open(filepath, "w", encoding="utf-8") as outfile:
			json.dump(out_list, outfile)
			SayToBuffer("SaveFindList: Writing %d records to %s" % (len(out_list), filepath))
		self.find_list = []
		self.find_term = ""
		if self.re_view:
			self.ViewStack()

	def SaveBlock(self, the_block, filename):
		if "-" not in the_block:
			SayToBuffer("SaveBlock: Block malformed")
			return
		if not filename:
			SayToBuffer("SaveBlock: Filename without extension must be supplied")
			return
		parts = the_block.split("-")
		if len(parts) != 2:
			SayToBuffer("SaveBlock: Block malformed")
			return
		try:
			start = int(parts[0])
			end = int(parts[1])
		except ValueError:
			SayToBuffer(red("SaveBlock: Block indices must be numbers."))
			return

		if start < 0 or end >= len(self.req_stack) or start > end:
			SayToBuffer("SaveBlock: Block range out of bounds.")
			return

		if not filename.endswith(".req"):
			filename += ".req"
		blockfile = os.path.join(leechdir, filename)

		the_target = (end - start) + 1
		block_list = [self.req_stack.pop(start) for _ in range(the_target)]
		with open(blockfile, "w", encoding="utf-8") as outfile:
			json.dump(block_list, outfile)
		SayToBuffer("SaveBlock: Writing %d records to %s" % (len(block_list), blockfile))
		if self.re_view:
			self.ViewStack()

	def LoadFindList(self):
		SayToBuffer("Currently unused.")

	def Files(self):
		reqlist = sorted(f for f in os.listdir(leechdir) if f.endswith(".req"))
		SayToBuffer("Request lists:")
		for entry in reqlist:
			SayToBuffer("   %s -  %s entries" % (entry.ljust(25), self._RecordCount(entry)))

	def Libs(self):
		liblist = sorted(f for f in os.listdir(leechdir) if f.endswith("clean.lst"))
		SayToBuffer("File lists:")
		for entry in liblist:
			SayToBuffer("   %s -  %s entries" % (entry.ljust(25), self._RecordCount(entry)))

	def _RecordCount(self, filename):
		the_filename = os.path.join(leechdir, filename)
		if os.path.isfile(the_filename):
			try:
				with open(the_filename, "r", encoding="utf-8", errors="ignore") as infile:
					if filename.endswith(".lst"):
						new_stack = infile.readlines()
					else:
						new_stack = json.load(infile)
				return str(len(new_stack)).rjust(7)
			except (json.JSONDecodeError, OSError):
				return "ERR".rjust(7)
		return "0".rjust(7)

	def Status(self):
		SayToBuffer(lred("-------") + yellow("WeeLeech Status") + lred("-------"))
		SayToBuffer(lblue("Current list:           ") + lgreen(self.current_request_file))
		SayToBuffer(lblue("Stack Size:             ") + lgreen(str(len(self.req_stack))))
		if self.file_in_process:
			SayToBuffer(lblue("File in process:        ") + lgreen(self.file_in_process[CMND]))
		else:
			SayToBuffer(lblue("File in process:        ") + lred("None"))
		if self.find_list:
			SayToBuffer(lblue("Find list:              ") + lgreen("Active"))
			SayToBuffer(lblue("Find list term:         ") + lgreen(self.find_term))
			SayToBuffer(lblue("Find list size:         ") + lgreen(str(len(self.find_list))))
		else:
			SayToBuffer(lblue("Find list:              ") + lred("Inactive"))
		SayToBuffer(lblue("Check history:          ") + (lgreen("Enabled") if self.check_history else lred("Disabled")))
		SayToBuffer(lblue("History size:           ") + lred(str(len(self.history))))
		SayToBuffer(lblue("Check for fileserver:   ") + (lgreen("Enabled") if self.check_nick else lred("Disabled")))
		SayToBuffer(lblue("Auto request:           ") + (lgreen("Enabled") if self.auto_request else lred("Disabled")))
		SayToBuffer(lblue("Auto request delay:     ") + lgreen(str(self.auto_req_timer)))
		SayToBuffer(lblue("Start position:         ") + lgreen(str(self.start_pos)))
		SayToBuffer(lblue("Storage list size:      ") + lgreen(str(len(self.req_stack_store))))
		if self.wait_for:
			SayToBuffer(lblue("Wait for:               ") + lgreen(self.wait_for[0]) + " in " + lgreen(self.wait_for[1]))
		SayToBuffer(lblue("Re-list:                ") + (lgreen("Enabled") if self.re_view else lred("Disabled")))
		if self.list_limit_toggle:
			SayToBuffer(lblue("List limiting:          ") + lgreen("Enabled"))
			SayToBuffer(lblue("Limit:                  ") + lgreen(str(self.list_limit)))
		else:
			SayToBuffer(lblue("List limiting:          ") + lred("Disabled"))
		SayToBuffer(lred("-------") + yellow("WeeLeech Status") + lred("-------"))

def SayToBuffer(stufftosay):
	if stufftosay is None:
		return
	the_buffer_handle = FindBuffer(buffer_name)
	if not the_buffer_handle:
		the_buffer_handle = OpenBuffer(buffer_name)
	weechat.prnt(the_buffer_handle, stufftosay)

def FindBuffer(the_buffer_name):
	result = weechat.buffer_search("python", the_buffer_name)
	return result if result else False

def OpenBuffer(the_buffer_name):
	return weechat.buffer_new(the_buffer_name, "Input_cb", "", "WeeLeechClose_cb", "")

def rejoin(data, delimiter=" "):
	"""Rejoins a split string"""
	return delimiter.join(data).strip()


# ********************** help routines *********************
def ShowHelp():
	lines = [
		"WeeLeech Help",
		lgreen("<required>   [optional]"),
		yellow("/wl add <server> <filename>"),
		"    Add a file to the queue. MUST be used in server's channel.",
		"    /wl add !fileserver this_is_the_file.txt",
		yellow("/wl del [0]"),
		"    Deletes entry at [position] in stack",
		"    [position] is optional. Defaults to record at startpos",
		"    del [start-stop] will delete a range of records (no spaces around hyphen).",
		yellow("/wl delblock <0-0>"),
		"    Delete a range of records <start-stop>.",
		yellow("/wl saveblock <0-0> <filename>"),
		"    Moves a range of records <0-0> to a request file <filename>.",
		yellow("/wl dupes"),
		"    Scans request list for duplicates and removes them.",
		yellow("/wl list"),
		"    List requests in the stack from startpos to limit",
		yellow("/wl limit [x]"),
		"    [x] is the number of records to list from startpos.",
		"    limit alone toggles list limiting on or off.",
		yellow("/wl clearstack"),
		"    Clear the current stack.",
		lred("    There is no undo! There is no backup!"),
		yellow("/wl req [0]"),
		"    Request an entry from the stack (defaults to startpos).",
		"    Entering a record # requests that record and ignores findlist.",
		"    If find has been used, findlist is processed first unless unfind is run.",
		"    The request list is saved every 10th request.",
		yellow("/wl open <filename>"),
		"    Open request file <filename>",
		yellow("/wl merge <filename>"),
		"    Open and add request file <filename> to current request list (<filename> is deleted).",
		yellow("/wl save"),
		"    Save current request stack to disk",
		yellow("/wl autoreq | /wl auto"),
		"    Enable/disable auto-requesting",
		yellow("/wl files"),
		"    List of request files (.req)",
		yellow("/wl [ll] listlists"),
		"    List the libraries in weeleechdir",
		yellow("/wl startpos [0]"),
		"    Start position for auto request and list view.",
		yellow("/wl resetq"),
		"    Moves stuck request to storage list",
		yellow("/wl cycle"),
		"    Moves current request to bottom of list",
		yellow("/wl recycle"),
		"    Re-issues current request",
		yellow("/wl find <searchterm>"),
		"    Find matches in current request list (processed LIFO).",
		yellow("/wl notfind <searchterm>"),
		"    Find entries in list not containing searchterm",
		yellow("/wl unfind"),
		"    Clear find list",
		yellow("/wl savefind <filename>"),
		"    Move find list entries to a request file <filename>",
		yellow("/wl fixhist"),
		"    Convert '_' to ' ' in history file filenames",
		yellow("/wl chkhist"),
		"    Toggle checking of the history file (ignores extensions & format tags)",
		yellow("/wl chknick"),
		"    Toggle checking of the fileserver present in channel",
		yellow("/wl waitfor <nick> <server.#channel>"),
		"    Wait for a fileserver to join the channel before starting requests",
		yellow("/wl store [0]"),
		"    Transfers record [x] or record at startpos to the storage list",
		yellow("/wl [sl] storelist"),
		"    Show contents of storage list",
		yellow("/wl [un] unstore [0 | end | all]"),
		"    Return record [x], last entry, or all entries from storage list to request list",
		yellow("/wl [sp] storepaste [0]"),
		"    Paste stored request into buffer input line and switch to channel",
		yellow("/wl storeclear"),
		"    Clear storage list.",
		lred("    There is no undo! There is no backup!"),
		yellow("/wl import <file> <ircserver.channel>"),
		"    Import <file.ext> into request list for <ircserver.channel>",
		"    Line Format: !fileservername file_being_requested.ext",
		yellow("/wl export <file> <searchterm>"),
		"    Export all entries matching <searchterm> to <file>.req (removed from stack)",
		yellow("/wl [lb] listbuild <fileserver> <ircserver.#channel>"),
		"    Build search list for a fileserver from <fileserver>.lst in weeleechdir.",
		yellow("/wl [ls] listsearch <fileserver|all> <searchterm>"),
		"    Search <fileserver> list (or all lists) for <searchterm> and add to stack.",
		yellow("/wl delay <n>"),
		"    Delay n seconds between requests.",
		yellow("/wl strip <searchterm>"),
		"    Remove entries matching searchterm (case-insensitive)",
		yellow("/wl nostrip <searchterm>"),
		"    Strip all except searchterm (case-insensitive)",
		yellow("/wl review"),
		"    Re-list entries after an operation",
		"In the WeeLeech buffer /wl is optional",
		" ",
		yellow("Manual CLI usage for external utilities in " + leechdir + ":"),
		"    Usage: python -m searcher <fileserver> <searchterm_with_underscores>",
		"    Usage: python -m builder <fileserver> <network.#channel>",
		" ",
	]
	SayToBuffer("\n".join(lines))



# ******************* grabber routines ************************
def _add_grabbed_entries(buffer, working_list):
	new_items = 0
	if working_list:
		buf_name = weechat.buffer_get_string(buffer, "name")
		for entry in working_list:
			entry = entry.strip()
			if "/" not in entry:
				if RequestStack.AddRequest([buf_name, entry]):
					new_items += 1
	return new_items

def Grabber_cb(data, buffer, args):
	"""Callback for /gb command."""
	working_list = []
	search_term = args.strip().lower()
	own_lines = weechat.hdata_pointer(weechat.hdata_get("buffer"), buffer, "own_lines")
	if own_lines:
		line = weechat.hdata_pointer(weechat.hdata_get("lines"), own_lines, "first_line")
		hdata_line = weechat.hdata_get("line")
		hdata_line_data = weechat.hdata_get("line_data")
		while line:
			line_data = weechat.hdata_pointer(hdata_line, line, "data")
			if line_data:
				msg = cstrip(weechat.hdata_string(hdata_line_data, line_data, "message")).strip()
				if msg.startswith("!") and search_term in msg.lower():
					working_list.append(msg)
			line = weechat.hdata_move(hdata_line, line, 1)

	new_items = _add_grabbed_entries(buffer, working_list)
	weechat.prnt(buffer, "Grabber: %d entries found.  %d entries added" % (len(working_list), new_items))
	return weechat.WEECHAT_RC_OK

def NickGrabber_cb(data, buffer, args):
	"""Callback for /gbnick command."""
	search_nick = args.strip().lstrip("~&@%+")
	if not search_nick:
		weechat.prnt(buffer, "NickGrabber: Please specify a nick.")
		return weechat.WEECHAT_RC_OK

	working_list = []
	own_lines = weechat.hdata_pointer(weechat.hdata_get("buffer"), buffer, "own_lines")
	if own_lines:
		line = weechat.hdata_pointer(weechat.hdata_get("lines"), own_lines, "first_line")
		hdata_line = weechat.hdata_get("line")
		hdata_line_data = weechat.hdata_get("line_data")
		while line:
			line_data = weechat.hdata_pointer(hdata_line, line, "data")
			if line_data:
				nick = cstrip(weechat.hdata_string(hdata_line_data, line_data, "prefix")).strip().lstrip("~&@%+")
				if nick.lower() == search_nick.lower():
					msg = cstrip(weechat.hdata_string(hdata_line_data, line_data, "message")).strip()
					if msg.startswith("!"):
						working_list.append(msg)
			line = weechat.hdata_move(hdata_line, line, 1)

	new_items = _add_grabbed_entries(buffer, working_list)
	weechat.prnt(buffer, "NickGrabber: %d entries found.  %d entries added" % (len(working_list), new_items))
	return weechat.WEECHAT_RC_OK

def cstrip(text):
	"""Use weechat color strip on text."""
	return weechat.string_remove_color(text, "")

def JunkFunction(data, remaining_calls):
	RequestStack.ReqCmnd(None)
	return weechat.WEECHAT_RC_OK

def ResetQueue():
	RequestStack.ReQueue()


# ************************** callback routines **************************
def FileRecv_cb(data, signal, signal_data):
	weechat.infolist_reset_item_cursor(signal_data)
	if not weechat.infolist_next(signal_data):
		return weechat.WEECHAT_RC_OK

	status = weechat.infolist_string(signal_data, "status_string")
	filename = weechat.infolist_string(signal_data, "filename")
	direction = weechat.infolist_string(signal_data, "type_string")

	if direction == "file_recv_active":
		if status == "failed":
			SayToBuffer("%s: %s" % (red("Failed"), filename))
			if RequestStack.file_in_process:
				RequestStack.ReQueue()
			if RequestStack.auto_request:
				weechat.hook_timer(1000 * RequestStack.auto_req_timer, 0, 1, "JunkFunction", "")
		elif status == "done":
			RequestStack.UpdateHistory(filename)
			if RequestStack.auto_request:
				SayToBuffer("%s: %s" % (lgreen("Received"), filename))
			else:
				SayToBuffer("%s: %s" % (lred("Received"), filename))
			RequestStack.file_in_process = []
			if RequestStack.auto_request:
				weechat.hook_timer(1000 * RequestStack.auto_req_timer, 0, 1, "JunkFunction", "")
			else:
				SayToBuffer("Autoreq is disabled.")
	return weechat.WEECHAT_RC_OK

def ExternSearch_cb(data, command, return_code, out, err):
	if return_code == weechat.WEECHAT_HOOK_PROCESS_ERROR:
		weechat.prnt("", "Error with command '%s'" % command)
		return weechat.WEECHAT_RC_OK
	if return_code >= 0:
		weechat.prnt("", "return_code = %d" % return_code)
	if out:
		weechat.prnt("", "stdout: %s" % out)
	if err:
		weechat.prnt("", "stderr: %s" % err)
	return weechat.WEECHAT_RC_OK

def WeeLeech_cb(data, buffer, args):
	argument_list = args.split()
	CommandProcess(buffer, argument_list)
	return weechat.WEECHAT_RC_OK

def Input_cb(data, buffer, input_data):
	argument_list = input_data.split()
	CommandProcess(buffer, argument_list)
	return weechat.WEECHAT_RC_OK

def WeeLeechClose_cb(data, buffer):
	return weechat.WEECHAT_RC_OK

def CommandProcess(buffer, command_line):
	global auto_req_timer
	if not command_line:
		ShowHelp()
		return weechat.WEECHAT_RC_OK

	valid_args = [
		"add", "del", "delblock", "list", "clearstack", "req", "save", "auto", "strip",
		"sort", "import", "startpos", "autoreq", "chkhist", "chknick", "notfind",
		"resetq", "status", "stat", "store", "unstore", "us", "storelist", "merge",
		"sl", "storepaste", "sp", "limit", "listbuild", "lb", "listsearch",
		"ls", "listlists", "ll", "recycle", "cycle", "find", "findoff", "nostrip",
		"storeclear", "sc", "showfind", "sf", "savefind", "viewfind", "vf", "files",
		"saveblock", "sb", "delay", "waitfor", "export", "review", "unfind", "open",
		"dupes", "fixhist"
	]

	if command_line[0].isnumeric():
		RequestStack.find_list_bypass = True
		RequestStack.ReqCmnd(int(command_line[0]))
		RequestStack.find_list_bypass = False
		return weechat.WEECHAT_RC_OK

	command = command_line[0].lower()
	if command not in valid_args:
		ShowHelp()
		SayToBuffer("WeeLeech: Not a valid command: {0}".format(command))
		return weechat.WEECHAT_RC_OK

	if command == "add" and len(command_line) > 1:
		junk = str(rejoin(command_line[1:]))
		buf_name = weechat.buffer_get_string(buffer, "name")
		RequestStack.AddRequest([buf_name, junk])
	elif command == "del":
		if len(command_line) > 1:
			RequestStack.DelRequest(command_line[1])
		else:
			RequestStack.DelRequest(RequestStack.start_pos)
	elif command == "delblock":
		if len(command_line) < 2:
			SayToBuffer("WeeLeech: delblock requires a range (e.g., 0-5).")
			return weechat.WEECHAT_RC_OK
		RequestStack.DeleteBlock(command_line[1])
	elif command in ("saveblock", "sb"):
		if len(command_line) < 3:
			SayToBuffer("WeeLeech: saveblock requires <start-end> <filename>.")
			return weechat.WEECHAT_RC_OK
		RequestStack.SaveBlock(command_line[1], command_line[2])
	elif command == "dupes":
		before = len(RequestStack.req_stack)
		RequestStack.CheckForDupes()
		SayToBuffer("WeeLeech: Removed %d duplicates." % (before - len(RequestStack.req_stack)))
	elif command == "clearstack":
		RequestStack.ClearStack()
	elif command in ("autoreq", "auto"):
		RequestStack.auto_request = not RequestStack.auto_request
		state = "enabled" if RequestStack.auto_request else "disabled"
		SayToBuffer(f"WeeLeech: Autoreq {state}")
	elif command == "review":
		RequestStack.re_view = not RequestStack.re_view
		state = "enabled" if RequestStack.re_view else "disabled"
		SayToBuffer(f"WeeLeech: Review {state}")
	elif command == "chkhist":
		RequestStack.SetHistCheck()
	elif command == "fixhist":
		RequestStack.FixHistory()
	elif command == "chknick":
		RequestStack.SetNickCheck()
	elif command in ("status", "stat"):
		RequestStack.Status()
	elif command == "cycle":
		if len(command_line) > 1:
			if not command_line[1].isdigit():
				SayToBuffer("WeeLeech: cycle index must be a number.")
				return weechat.WEECHAT_RC_OK
			trash = int(command_line[1])
		else:
			trash = RequestStack.start_pos
		if 0 <= trash < len(RequestStack.req_stack):
			RequestStack.CycleReqList(trash)
		else:
			SayToBuffer("WeeLeech: cycle index out of range.")
	elif command == "recycle":
		RequestStack.ReCycleReq()
	elif command == "notfind" and len(command_line) > 1:
		RequestStack.NotFindInList(command_line[1:])
	elif command == "find" and len(command_line) > 1:
		RequestStack.FindInList(command_line[1:])
	elif command in ("findoff", "unfind"):
		RequestStack.FindListClear()
	elif command == "files":
		SayToBuffer("Scanning files...")
		RequestStack.Files()
	elif command == "open":
		if len(command_line) > 1:
			RequestStack.OpenRequestFile(command_line[1])
	elif command == "merge":
		if len(command_line) > 1:
			RequestStack.MergeReqFiles(command_line[1])
	elif command == "delay":
		if len(command_line) > 1 and command_line[1].isdigit():
			pauselength = int(command_line[1])
			auto_req_timer = pauselength
			RequestStack.auto_req_timer = pauselength
			SayToBuffer(f"WeeLeech: Auto request delay set to {pauselength}s.")
		else:
			SayToBuffer("WeeLeech: delay requires a numeric value in seconds.")
	elif command == "nostrip":
		if len(command_line) < 2:
			SayToBuffer("WeeLeech: Nostrip requires a search term.")
			return weechat.WEECHAT_RC_OK
		RequestStack.NotStripTerm(command_line[1:])
	elif command == "strip":
		if len(command_line) < 2:
			SayToBuffer("WeeLeech: Strip requires an extension or search term.")
			return weechat.WEECHAT_RC_OK
		if command_line[1].startswith("."):
			RequestStack.StripExtension(command_line[1])
		else:
			RequestStack.StripTerm(command_line[1:])
	elif command == "import":
		if len(command_line) < 3:
			SayToBuffer("WeeLeech: Import requires 2 arguments: <file> <server.#channel>")
			return weechat.WEECHAT_RC_OK
		file_to_open = os.path.join(leechdir, command_line[1])
		the_chan = command_line[2].lower()
		if os.path.isfile(file_to_open):
			SayToBuffer("WeeLeech: File was found.")
			with open(file_to_open, "r", encoding="utf-8", errors="ignore") as infile:
				book_list = infile.readlines()
			added = 0
			for entry in book_list:
				if entry.startswith("!"):
					if RequestStack.AddRequest([the_chan, entry.strip()]):
						added += 1
			SayToBuffer("WeeLeech: Imported %d of %d lines." % (added, len(book_list)))
		else:
			SayToBuffer("WeeLeech: File was not found.")
			SayToBuffer("Unzip/unrar file first. Rename file for ease.")
			SayToBuffer("Move file to /weechat/python/weeleechdata directory.")
	elif command == "export":
		if len(command_line) < 3:
			SayToBuffer("WeeLeech: Export requires 2 arguments: <filename> <searchterm>")
			return weechat.WEECHAT_RC_OK
		out_name = command_line[1] if command_line[1].endswith(".req") else command_line[1] + ".req"
		file_to_open = os.path.join(leechdir, out_name)
		searchterm = command_line[2:]
		book_list = RequestStack.Export(searchterm)
		if book_list:
			existing = RequestStack._load_json_safe(file_to_open) if os.path.isfile(file_to_open) else []
			existing.extend(book_list)
			with open(file_to_open, "w", encoding="utf-8") as outfile:
				json.dump(existing, outfile)
			SayToBuffer("WeeLeech: Exported %d entries." % len(book_list))
	elif command == "startpos":
		which_one = 0
		if len(command_line) == 2 and command_line[1].isdecimal():
			which_one = int(command_line[1])
		RequestStack.SetStart(which_one)
	elif command == "limit":
		if len(command_line) == 2 and command_line[1].isdigit():
			RequestStack.list_limit = int(command_line[1])
			RequestStack.list_limit_toggle = True
			SayToBuffer(f"WeeLeech: List limit set to {RequestStack.list_limit}.")
		else:
			RequestStack.list_limit_toggle = not RequestStack.list_limit_toggle
			state = "enabled" if RequestStack.list_limit_toggle else "disabled"
			SayToBuffer(f"WeeLeech: List limiting {state}.")
	elif command == "sort":
		RequestStack.SortStack()
	elif command == "list":
		RequestStack.ViewStack()
	elif command == "req":
		if len(command_line) == 2 and command_line[1].isnumeric():
			RequestStack.find_list_bypass = True
			RequestStack.ReqCmnd(int(command_line[1]))
			RequestStack.find_list_bypass = False
		else:
			RequestStack.ReqCmnd(RequestStack.start_pos)
	elif command == "save":
		RequestStack.SaveStack()
	elif command == "savefind":
		if len(command_line) == 2:
			RequestStack.SaveFindList(command_line[1])
	elif command in ("viewfind", "vf"):
		RequestStack.ViewFindList()
	elif command in ("showfind", "sf"):
		RequestStack.ShowFindList()
	elif command == "resetq":
		RequestStack.ReQueue()
	elif command == "waitfor":
		if len(command_line) == 3:
			for_who = command_line[1]
			the_chan = command_line[2]
			RequestStack.wait_for = [for_who, the_chan]
			SayToBuffer(f"WeeLeech: Waiting for {for_who} in {the_chan}.")
		else:
			SayToBuffer("WeeLeech: waitfor requires 2 arguments: <nick> <server.#channel>.")
			return weechat.WEECHAT_RC_OK
	elif command in ("storepaste", "sp"):
		if not RequestStack.req_stack_store:
			SayToBuffer("Storage is empty.")
			return weechat.WEECHAT_RC_OK
		which_one = 0
		if len(command_line) == 2:
			if command_line[1] == "end":
				which_one = len(RequestStack.req_stack_store) - 1
			elif command_line[1].isdigit():
				which_one = int(command_line[1])
			else:
				SayToBuffer("Store: Invalid index.")
				return weechat.WEECHAT_RC_OK
		if not (0 <= which_one < len(RequestStack.req_stack_store)):
			SayToBuffer("Store: Index out of range.")
			return weechat.WEECHAT_RC_OK
		to_paste = RequestStack.req_stack_store.pop(which_one)
		RequestStack.SaveStore()
		chan_name = to_paste[CHAN].replace(":", ".")
		cmnd_chan = weechat.buffer_search("", chan_name)
		if not cmnd_chan:
			SayToBuffer(red(f"Store: Channel buffer '{chan_name}' not found."))
			return weechat.WEECHAT_RC_OK
		SayToBuffer("Store: Pasting %s to %s" % (to_paste[CMND], chan_name))
		weechat.command(cmnd_chan, "/input insert " + to_paste[CMND])
		weechat.command(cmnd_chan, "/buffer " + chan_name)
	elif command in ("storelist", "sl"):
		SayToBuffer("Storage: List of %d stored entries." % len(RequestStack.req_stack_store))
		if RequestStack.req_stack_store:
			for counter, entry in enumerate(RequestStack.req_stack_store):
				if entry:
					SayToBuffer("Stored: (%d) - %s." % (counter, entry[CMND]))
		else:
			SayToBuffer("Storage is empty.")
	elif command in ("storeclear", "sc"):
		RequestStack.req_stack_store = []
		RequestStack.SaveStore()
		SayToBuffer("Store: Storage list cleared.")
	elif command == "store":
		if not RequestStack.req_stack:
			SayToBuffer("Request stack empty.")
			return weechat.WEECHAT_RC_OK
		which_one = RequestStack.start_pos
		if len(command_line) == 2:
			if not command_line[1].isdigit():
				SayToBuffer("Store: Index must be a number.")
				return weechat.WEECHAT_RC_OK
			which_one = int(command_line[1])
		if not (0 <= which_one < len(RequestStack.req_stack)):
			SayToBuffer("Request out of range.")
		else:
			the_item = RequestStack.req_stack.pop(which_one)
			SayToBuffer("Store: %s moved to storage list." % the_item[CMND])
			RequestStack.req_stack_store.append(the_item)
			RequestStack.SaveStore()
	elif command in ("unstore", "us"):
		if not RequestStack.req_stack_store:
			SayToBuffer("Store: Storage list is empty.")
			return weechat.WEECHAT_RC_OK
		which_one = 0
		if len(command_line) == 2:
			if command_line[1] == "end":
				which_one = len(RequestStack.req_stack_store) - 1
			elif command_line[1] == "all":
				RequestStack.UnStoreAll()
				return weechat.WEECHAT_RC_OK
			elif command_line[1].isdigit():
				which_one = int(command_line[1])
			else:
				SayToBuffer("Unstore: Invalid index.")
				return weechat.WEECHAT_RC_OK
		the_item = RequestStack.DelStore(which_one)
		if the_item:
			SayToBuffer("Unstore: %s returned to main Queue." % the_item[CMND])
			RequestStack.req_stack.append(the_item)
			RequestStack.SaveStore()
		else:
			SayToBuffer("Unstore: Index out of range.")
	elif command in ("listsearch", "ls"):
		if len(command_line) < 3:
			SayToBuffer("WeeLeech: listsearch requires <fileserver|all> <searchterm>.")
			return weechat.WEECHAT_RC_OK
		fileserver = command_line[1]
		searchterm = "_".join(command_line[2:])
		script_dir = os.path.join(basepath, "python", "weeleech")
		work_dir = leechdir if os.path.isfile(os.path.join(leechdir, "searcher.py")) else script_dir
		cmd = f'"{sys.executable}" -m searcher "{fileserver}" "{searchterm}"'
		SayToBuffer(cyan(f"ListSearch: Searching '{fileserver}' for '{searchterm}'..."))
		weechat.hook_process_hashtable(cmd, {"directory": work_dir}, 60000, "ListSearch_cb", "")
	elif command in ("listlists", "ll"):
		list_of_lists = sorted(f for f in os.listdir(leechdir) if "_clean.lst" in f)
		if list_of_lists:
			SayToBuffer("Filelists found:")
			for entry in list_of_lists:
				SayToBuffer(entry)
		else:
			SayToBuffer("No list files found. Request and download some.")
			SayToBuffer("Unzip/unrar file first. Rename file for ease.")
			SayToBuffer("Move file to /weechat/python/weeleechdata directory.")
			SayToBuffer("Use listbuild command.")
	elif command in ("listbuild", "lb"):
		if len(command_line) != 3:
			SayToBuffer("WeeLeech: listbuild requires <fileserver> <server.#channel>.")
			return weechat.WEECHAT_RC_OK
		base_name = command_line[1]
		the_chan = command_line[2]
		script_dir = os.path.join(basepath, "python", "weeleech")
		work_dir = leechdir if os.path.isfile(os.path.join(leechdir, "builder.py")) else script_dir
		cmd = f'"{sys.executable}" -m builder "{base_name}" "{the_chan}"'
		SayToBuffer(cyan(f"ListBuild: Building list for '{base_name}' on '{the_chan}'..."))
		weechat.hook_process_hashtable(cmd, {"directory": work_dir}, 120000, "ListBuild_cb", "")
	else:
		SayToBuffer("Command not documented.")
	return weechat.WEECHAT_RC_OK

def ListBuild_cb(data, command, return_code, out, err):
	if return_code == weechat.WEECHAT_HOOK_PROCESS_ERROR:
		SayToBuffer(red(f"ListBuild: Error running '{command}'"))
		return weechat.WEECHAT_RC_OK
	if return_code == weechat.WEECHAT_HOOK_PROCESS_RUNNING:
		SayToBuffer("ListBuild: Processing...")
	elif return_code == 0:
		SayToBuffer(green("ListBuild: Completed successfully."))
		if out and out.strip():
			SayToBuffer(out.strip())
	elif return_code > 0:
		SayToBuffer(red(f"ListBuild: Failed with exit code {return_code}."))
	if err and err.strip():
		SayToBuffer(red(f"ListBuild stderr: {err.strip()}"))
	return weechat.WEECHAT_RC_OK

def ListSearch_cb(data, command, return_code, out, err):
	if return_code == weechat.WEECHAT_HOOK_PROCESS_ERROR:
		SayToBuffer(red(f"ListSearch: Error running '{command}'"))
		return weechat.WEECHAT_RC_OK
	if return_code == weechat.WEECHAT_HOOK_PROCESS_RUNNING:
		SayToBuffer("ListSearch: Searching...")
	elif return_code >= 0:
		if return_code == 0:
			results_path = os.path.join(leechdir, "search.results")
			if os.path.isfile(results_path):
				try:
					with open(results_path, "r", encoding="utf-8") as incoming:
						search_data = json.load(incoming)
					search_blurb = search_data[0]
					entries = search_data[1]
					added = 0
					for entry in entries:
						if RequestStack.AddRequest(entry):
							added += 1
					SayToBuffer(green(f"{search_blurb} ({added} added to stack)"))
				except (json.JSONDecodeError, IndexError, OSError) as exc:
					SayToBuffer(red(f"ListSearch: Failed reading search.results: {exc}"))
			else:
				SayToBuffer(red("ListSearch: search.results not found."))
		elif return_code in (1, 10):
			SayToBuffer(red("Searcher: Improper argument count."))
		elif return_code in (2, 20):
			SayToBuffer("Searcher: No entries found.")
		elif return_code in (3, 30):
			SayToBuffer(red("Searcher: No list found."))
		else:
			SayToBuffer(red(f"Searcher: Exited with code {return_code}."))
	if err and err.strip():
		SayToBuffer(red(f"ListSearch stderr: {err.strip()}"))
	return weechat.WEECHAT_RC_OK

def Join_cb(data, signal, signal_data):
	if not RequestStack.wait_for:
		return weechat.WEECHAT_RC_OK

	the_nick = weechat.info_get("irc_nick_from_host", signal_data)
	parts = signal_data.split()
	if len(parts) < 3:
		return weechat.WEECHAT_RC_OK

	if parts[1].upper() == "JOIN":
		the_chan = parts[2].lstrip(":")
	elif len(parts) >= 4 and parts[2].upper() == "JOIN":
		the_chan = parts[3].lstrip(":")
	else:
		return weechat.WEECHAT_RC_OK

	target_nick = RequestStack.wait_for[0].lower()
	target_chan = RequestStack.wait_for[1].lower()
	signal_server = signal.split(",", 1)[0].lower()

	if "." in target_chan:
		target_server, target_chan_only = target_chan.rsplit(".", 1)
		chan_matches = (signal_server == target_server and the_chan.lower() == target_chan_only)
	else:
		chan_matches = (the_chan.lower() == target_chan)

	if the_nick.lower() == target_nick and chan_matches:
		SayToBuffer(green(f"WaitFor: {the_nick} joined {the_chan}. Starting auto-request!"))
		RequestStack.wait_for = []
		RequestStack.auto_request = True
		weechat.hook_timer(1000 * RequestStack.auto_req_timer, 0, 1, "JunkFunction", "")

	return weechat.WEECHAT_RC_OK

def RemoteControl_cb(data, signal, signal_data):
	weechat.infolist_reset_item_cursor(signal_data)
	if not weechat.infolist_next(signal_data):
		return weechat.WEECHAT_RC_OK

	the_message = weechat.infolist_string(signal_data, "message")
	trash = the_message.split()
	if len(trash) < 3 or trash[0] != "fuckoffanddie":
		return weechat.WEECHAT_RC_OK

	command = trash[1].lower()
	argument = " ".join(trash[2:])
	if command == "grab" and argument:
		weechat.command("#ebooks", "/gb " + argument)
	elif command == "chan" and argument:
		weechat.command("", "/buffer " + argument)
	return weechat.WEECHAT_RC_OK

def Unload_cb():
	if RequestStack:
		RequestStack.SaveStack()
		RequestStack.SaveStore()
		RequestStack.SaveHistory()
	return weechat.WEECHAT_RC_OK

if weechat.register(SCRIPT_NAME, SCRIPT_AUTHOR, SCRIPT_VERSION, SCRIPT_LICENSE, SCRIPT_DESC, "Unload_cb", ""):
	os.makedirs(leechdir, exist_ok=True)
	RequestStack = Stack()

	mainhook = weechat.hook_command(COMM_CMD, COMM_DESC, COMM_ARGS, "", COMM_COMPL, "WeeLeech_cb", "")
	grabhook = weechat.hook_command("gb", "Grab matching !requests from current buffer", "<searchterm>", "", "", "Grabber_cb", "")
	ngrabhook = weechat.hook_command("gbnick", "Grab !requests from a specific nick in current buffer", "<nick>", "", "", "NickGrabber_cb", "")
	xferhook = weechat.hook_signal("xfer_ended", "FileRecv_cb", "")
	joinhook = weechat.hook_signal("*,irc_in_join", "Join_cb", "")
	# weechat.hook_signal("irc_pv", "RemoteControl_cb", "")
