import os
import json
import weechat

#To Do:
#implement checking channel for server before requesting		DONE
#implement grab by requesters nick								DONE
#implement listing constraints
	#list command should start at startpos						DONE
	#notice of remaining entries at end of list if not 0		DONE
	#implement adjustable constraints to list view				DONE
#better comparison routines
	#remove (epub) and such before compare		in process
	#remove file extension before compare		in process


SCRIPT_NAME = "WeeLeech"
SCRIPT_AUTHOR = "Jefren"
SCRIPT_VERSION = "1.0"
SCRIPT_LICENSE = "GPL3"
SCRIPT_DESC = "DCC downloading utility"

COMM_CMD = "wl"
COMM_DESC = "DCC downloading utility"
COMM_ARGS = "[add [command] | del [index] | new [list] | dellist [list] | list | clear | req | listview]"
COMM_COMPL = "add|del|list|req|new|listview|dellist"

weechat.register("weeleech.py", "jefrendraehd@gmail.com", "1.0", "GPL3", "DCC downloading utility", "", "")


CHAN = 0
CMND = 1
auto_request = 0
auto_req_pos = 0
auto_req_timer = 10		# 10 seconds
#timed_save_timer = 300		# 5 minutes
verbose = False

Request_Stack = []
cmdlist_is_empty = True
stack_is_empty = True
buffer_name = "WeeLeech"

basepath = weechat.info_get("weechat_data_dir","")
leechdir = basepath + "/python/weeleechdata/"
stack_file = leechdir + "weeleech.stk"
stack_store_file = leechdir + "weeleech.str"
history_file = leechdir + "weeleech.hst"
fixed_hist_file = leechdir + "weeleech.hst.fix"
format_list = ["(epub)", "(mobi)", "(lit)", "(pdb)", "(pdf)", "(retail)"]
extension_list = [".epub", ".mobi", ".lit", ".pdb", ".pdf", ".zip", ".rar"]

#remote access setup

# remote cmnd = /msg <this_nick> grab | search | start | set_var  <keywords>

def green(a_string, bg_color=None):
	if bg_color:
		return weechat.color("green,"+bg_color) + a_string + weechat.color("chat")
	else:
		return weechat.color("green") + a_string + weechat.color("chat")

def lgreen(a_string, bg_color=None):
	if bg_color:
		return weechat.color("lightgreen,"+bg_color) + a_string + weechat.color("chat")
	else:
		return weechat.color("lightgreen") + a_string + weechat.color("chat")

def blue(a_string, bg_color=None):
	if bg_color:
		return weechat.color("blue,"+bg_color) + a_string + weechat.color("chat")
	else:
		return weechat.color("blue") + a_string + weechat.color("chat")

def lblue(a_string, bg_color=None):
	if bg_color:
		return weechat.color("lightblue,"+bg_color) + a_string + weechat.color("chat")
	else:
		return weechat.color("lightblue") + a_string + weechat.color("chat")

def cyan(a_string, bg_color=None):
	if bg_color:
		return weechat.color("cyan,"+bg_color) + a_string + weechat.color("chat")
	else:
		return weechat.color("cyan") + a_string + weechat.color("chat")

def lcyan(a_string, bg_color=None):
	if bg_color:
		return weechat.color("lightcyan,"+bg_color) + a_string + weechat.color("chat")
	else:
		return weechat.color("lightcyan") + a_string + weechat.color("chat")

def yellow(a_string, bg_color=None):
	if bg_color:
		return weechat.color("yellow,"+bg_color) + a_string + weechat.color("chat")
	else:
		return weechat.color("yellow") + a_string + weechat.color("chat")

def magenta(a_string, bg_color=None):
	if bg_color:
		return weechat.color("magenta,"+bg_color) + a_string + weechat.color("chat")
	else:
		return weechat.color("magenta") + a_string + weechat.color("chat")

def lmagenta(a_string, bg_color=None):
	if bg_color:
		return weechat.color("lmagenta,"+bg_color) + a_string + weechat.color("chat")
	else:
		return weechat.color("lmagenta") + a_string + weechat.color("chat")

def white(a_string, bg_color=None):
	if bg_color:
		return weechat.color("white,"+bg_color) + a_string + weechat.color("chat")
	else:
		return weechat.color("white") + a_string + weechat.color("chat")

def brown(a_string, bg_color=None):
	if bg_color:
		return weechat.color("brown,"+bg_color) + a_string + weechat.color("chat")
	else:
		return weechat.color("brown") + a_string + weechat.color("chat")



def red(a_string, bg_color=None):
	if bg_color:
		return weechat.color("red,"+bg_color) + a_string + weechat.color("chat")
	else:
		return weechat.color("red") + a_string + weechat.color("chat")

def lred(a_string, bg_color=None):
	if bg_color:
		return weechat.color("lightred,"+bg_color) + a_string + weechat.color("chat")
	else:
		return weechat.color("lightred") + a_string + weechat.color("chat")



class Stack():

	def __init__(self):
		self.req_stack = []			# [ [channel, command],  [channel, command],  [channel, command] ]
		self.req_stack_store = []		#same format as req_stack
		self.find_list = []   #list to hold find results
		self.current_stack_name = ""
		self.entry = []						# [channel, command]  adds to current stack
		self.buffer_name = buffer_name
		self.file_in_process = []		#same format as req_stack. one entry only
		self.cmd_history = []
		self.check_history = True
		self.check_nick = True
		self.auto_request = False
		self.start_pos = 0
		self.list_limit = self.start_pos + 20
		self.list_limit_toggle = True
		self.save_counter = 0
		self.save_timer = 10
		self.LoadStack()
		self.LoadStore()
		self.LoadHistory()

		OpenBuffer("WeeLeech")

	def SaveStack(self):
		if self.req_stack:
			SayToBuffer("WeeLeech", green("Saving %d entries") %(len(self.req_stack)))
		else:
			SayToBuffer("WeeLeech", "Saving empty command stack.")
		with open(stack_file, 'w') as outfile:
			json.dump(self.req_stack, outfile)
			outfile.close()

	def SaveStore(self):
		if self.req_stack_store:
			SayToBuffer("WeeLeech", "Saving %d stored entries" %(len(self.req_stack_store)))
		else:
			SayToBuffer("WeeLeech", "Saving empty storage stack.")
		with open(stack_store_file, 'w') as outfile:
			json.dump(self.req_stack_store, outfile)
			outfile.close()

	def CleanList(self, the_list):		#removes blank entries from a list
		rvalue = []
		for entry in the_list:
			if entry:
				rvalue.append(entry)
		return rvalue

	def LoadStore(self):
		if os.path.isfile((stack_store_file)):
			with open(stack_store_file, 'r') as infile:
				self.req_stack_store = json.load(infile)
				infile.close()
				self.req_stack_store = self.CleanList(self.req_stack_store)
			SayToBuffer("WeeLeech", "WeeLeech: Loaded %d stored entries." %(len(self.req_stack_store)))

	def LoadStack(self):
		if os.path.isfile((stack_file)):
			with open(stack_file, 'r') as infile:
				self.req_stack = json.load(infile)
				infile.close()
				self.req_stack = self.CleanList(self.req_stack)
			SayToBuffer("WeeLeech", "WeeLeech: Loaded %d entries." %(len(self.req_stack)))
			cmdlist_is_empty = False
			stack_is_empty = False
		else:
			SayToBuffer("WeeLeech", "No Stack file found.")
			self.current_stack_name = "Default"
			cmdlist_is_empty = True
			stack_is_empty = True

	def LoadHistory(self):
		if os.path.isfile((history_file)):
			with open(history_file, 'r') as infile:
				self.cmd_history = json.load(infile)
				infile.close()
			SayToBuffer("WeeLeech", "Request History: Loaded %d entries." %(len(self.cmd_history)))

	def SaveHistory(self):
		with open(history_file, 'w') as outfile:
			json.dump(self.cmd_history, outfile)
			outfile.close()

	def SetStart(self, startpos):		#applies to list and req
		if startpos < (len(self.req_stack)-1):
			self.start_pos = startpos
			SayToBuffer("WeeLeech", "Start position set to %d" %(startpos))
			self.list_limit = self.start_pos + 20
		else:
			SayToBuffer("WeeLeech", "Start position not set to %d. Out of range." %(startpos))

	def StackSearch(self, search_term):
		search_term = self.RemoveRequestCommand(search_term)
		for entry in self.req_stack:
			book_title = self.RemoveRequestCommand(entry[1])
			if search_term == book_title:
				return True
		return False

	def RemoveRequestCommand(self, book_entry):
		trash = book_entry.split()
		trash = trash[1:]
		book_title = ' '.join(trash)
		return book_title

	def HistorySearch(self, search_term):
		#search_term = self.RemoveExtension(search_term)
		#search_term = self.RemoveFormatTags(search_term)

		for entry in self.cmd_history:
			hist_entry = entry
			#hist_entry = self.RemoveExtension(hist_entry)
			#hist_entry = self.RemoveFormatTags(hist_entry)
			if search_term.strip() == hist_entry.strip():
#				SayToBuffer("WeeLeech", "Search term = %s" %(search_term))
#				SayToBuffer("WeeLeech", "History entry = %s" %(hist_entry))
				return True
		return False

	def RemoveExtension(self, the_filename):
		for entry in extension_list:
			if the_file[:-4] in entry:
				rvalue = the_filename[0:-4]
		if rvalue:
			return rvalue
		else:
			return None

	def RemoveFormatTags(self, book_title):
		rvalue = []
		working_list = book_title.split(" ")
		for entry in working_list:
			if not entry in format_list:
				rvalue.append(entry)
		just_title = " ".join(rvalue)
		return just_title

	def UpdateHistory(self, file_name):
		self.cmd_history.append(file_name)
		self.SaveHistory()

	def StripGarbage(self, line_to_strip):
		return_line = line_to_strip
		if "::INFO::" in line_to_strip:
			to_pos = line_to_strip.find('::INFO::')
			return_line = line_to_strip[:to_pos]
		return return_line.strip()

	def SetNickCheck(self):
		if self.check_nick:
			self.check_nick = False
			SayToBuffer("WeeLeech", "Nick check disabled.")
		else:
			self.check_nick = True
			SayToBuffer("WeeLeech", "Nick check enabled.")

	def SetHistCheck(self):
		if self.check_history:
			self.check_history = False
			SayToBuffer("WeeLeech", "History check disabled.")
		else:
			self.check_history = True
			SayToBuffer("WeeLeech", "History check enabled.")

	def AddRequest(self, rqst):
#		print(rqst)
		rqst[1] = self.StripGarbage(rqst[1])
		if self.StackSearch(rqst[1]):
			if verbose:
				SayToBuffer("WeeLeech", "Rejected: %s is already in the Stack" %(rqst[1]))
			return False
		if self.check_history:
			if self.HistorySearch(self.RemoveRequestCommand(rqst[1])):
				if verbose:
					SayToBuffer("WeeLeech", "Rejected: %s is already in the History" %(rqst[1]))
				return False
		self.req_stack.append(rqst)
		SayToBuffer("WeeLeech", "Added: %s " %(rqst[1]))
		return True

	def DelCmd(self, stack_pos):
		junk = self.req_stack.pop(stack_pos)
		if junk[1].startswith('!'):
			self.UpdateHistory(self.RemoveRequestCommand(junk[1]))
		else:
			self.UpdateHistory(junk[1])
		SayToBuffer("WeeLeech", "WeeLeech: Removed to History : %s" %(junk[1]))

	def DelStore(self, stack_pos):
		junk = self.req_stack_store.pop(stack_pos)
		if junk[1].startswith('!'):
			self.UpdateHistory(self.RemoveRequestCommand(junk[1]))
		else:
			self.UpdateHistory(junk[1])
		SayToBuffer("WeeLeech", "WeeLeech: Unstored to History : %s" %(junk[1]))
		return junk

	def UnStoreAll(self):
		for entry in self.req_stack_store:
			self.req_stack.append(entry)
		self.req_stack_store = []
		self.SaveStore()
		SayToBuffer("WeeLeech", "WeeLeech: Storage cleared to request stack")
		return

	def SortStack(self):
		SayToBuffer("WeeLeech", "Sorting request stack.")
		self.req_stack.sort()

	def ViewStack(self):
		if not self.req_stack:
			SayToBuffer("WeeLeech", "Request stack empty.")
			return
		for counter, entry in enumerate(self.req_stack):
			if counter >= self.start_pos:
				if self.list_limit_toggle:
					if counter <= (self.start_pos + self.list_limit):
						line = str(counter) + ". " + entry[CMND] + " :: " + entry[CHAN]
						SayToBuffer(self.buffer_name, line)
				else:
					line = str(counter) + ". " + entry[CMND] + " :: " + entry[CHAN]
					SayToBuffer(self.buffer_name, line)

	def ClearStack(self):
		self.req_stack = []
		self.start_pos = 0
		self.list_limit = 0
		SayToBuffer("WeeLeech", "Request stack cleared.")

	def StripExtension(self, the_ext):
		new_list = []
		count_new = count_old = 0
		if the_ext:
			for entry in self.req_stack:
				count_old += 1
				if not entry[CMND].endswith(the_ext):
					count_new += 1
					new_list.append(entry)
			if new_list:
				self.req_stack = new_list
				self.ViewStack()
				SayToBuffer("WeeLeech", "%d entries removed." %(count_old-count_new))

	def StripTerm(self, searchterm):
		new_list = []
		count_new = count_old = 0
		if type(searchterm) == list:
			searchterm = " ".join(searchterm)
		if searchterm:
			for entry in self.req_stack:
				count_old += 1
				if not searchterm in entry[CMND]:
					count_new += 1
					new_list.append(entry)
			if new_list:
				self.req_stack = new_list
				self.ViewStack()
				SayToBuffer("WeeLeech", "%d entries removed." %(count_old-count_new))

	def NotStripTerm(self, searchterm):
		new_list = []
		count_new = count_old = 0
		if type(searchterm) == list:
			searchterm = " ".join(searchterm)
		if searchterm:
			searchterm = searchterm.lower()
			for entry in self.req_stack:
				count_old += 1
				temp = entry[CMND]
				if searchterm in temp.lower():
					count_new += 1
					new_list.append(entry)
			if new_list:
				self.req_stack = new_list
				self.ViewStack()
		SayToBuffer("WeeLeech", "%d entries removed." %(count_old-count_new))

	def ReqCmnd(self, ndex):
		if self.file_in_process:
			SayToBuffer("WeeLeech", "File already processing.")
			return
		if ndex == None:
			ndex = self.start_pos
		if len(self.req_stack) < 1:
			SayToBuffer("WeeLeech", "Request stack empty.")
			self.auto_request = False
			self.SaveStack()
		elif ndex > (len(self.req_stack) - 1):
			SayToBuffer("WeeLeech", "Request stack limit = %d" %(len(self.req_stack)-1))
			self.start_pos = 0
		else:
			cmnd_out = self.req_stack[ndex][1].strip()
			chan_name = self.req_stack[ndex][0].replace(":", ".")
			if self.check_nick:
				if not self.ServerIsInChannel(chan_name, cmnd_out):
					return
			cmnd_chan = weechat.buffer_search("", chan_name)
			weechat.command(cmnd_chan, cmnd_out)
			self.file_in_process = self.req_stack.pop(ndex)
			if self.save_counter == self.save_timer:
				self.save_counter = 0
				self.SaveStack()
			else:
				self.save_counter += 1
			SayToBuffer("WeeLeech", "Requested: %s" %(cmnd_out))

	def CycleReqList(self):
		holding = self.req_stack.pop(self.start_pos)
		self.req_stack.append(holding)
		SayToBuffer("WeeLeech", "%s moved to end of request list." %(holding[1]))

	def ReCycleReq(self):
		cmnd_out = self.file_in_process[1].strip()
		chan_name = self.file_in_process[0].replace(":", ".")
		if self.check_nick:
			if not self.ServerIsInChannel(chan_name, cmnd_out):
				return
			cmnd_chan = weechat.buffer_search("", chan_name)
			weechat.command(cmnd_chan, cmnd_out)
			SayToBuffer("WeeLeech", "Re-Requested: %s" %(cmnd_out))

	def ReQueue(self):
		if self.file_in_process:
			self.req_stack_store.append(self.file_in_process)
			self.SaveStore()
			SayToBuffer("WeeLeech", "WeeLeech: " + self.file_in_process[1] + " moved to holding list.")
			self.file_in_process = []

	def FindInList(self, stuff_to_find):
		temp_list = []
		counter = 0
		if type(stuff_to_find) == list:
			stuff_to_find = " ".join(stuff_to_find)
			stuff_to_find = stuff_to_find.lower()
		for entry in self.req_stack:
			the_title = entry[1].lower()
			if stuff_to_find in the_title:
				temp_list.append([counter, entry])
			counter += 1
		if temp_list:
			self.find_list = temp_list
			self.ShowFindList()
		else:
			SayToBuffer(self.buffer_name, "Nothing found")

	def ShowFindList(self):
		for entry in self.find_list:
			line = str(entry[0]) + ". " + entry[1][CMND] + " :: " + entry[1][CHAN]
			SayToBuffer(self.buffer_name, line)
		msg = "Found " + str(len(self.find_list)) + " items"
		SayToBuffer(self.buffer_name, msg)

	def ServerIsInChannel(self, chan_data, cmnd_out):
		user_list = []
		server, channel = chan_data.split(".")
#		print(server)
#		print(channel)
		a_list = cmnd_out.split(" ")
		the_server_nick = a_list[0][1:]		#this should remove the exclamation point
		if the_server_nick.lower() == "tnw-new":
			the_server_nick = "TNW"
		nick_infolist = weechat.infolist_get('irc_nick', '', '%s,%s' %(server, channel))
		while weechat.infolist_next(nick_infolist):
			a_user = weechat.infolist_string(nick_infolist, "name")
			user_list.append(a_user.lower())
		if the_server_nick.lower() in user_list:
			rvalue = True
		else:
			rvalue = False
			SayToBuffer("WeeLeech", "Server %s is not in channel %s." %(the_server_nick, channel))
		weechat.infolist_free(nick_infolist)
		return rvalue

	def Status(self):
		SayToBuffer("WeeLeech", red("-------") + blue("WeeLeech Status") + red("-------"))
		
		
	#	SayToBuffer("WeeLeech", "-------%sWeeLeech Status%s-------" %(weechat.color("yellow"), weechat.color("chat")))
		SayToBuffer("WeeLeech", "%sStack size%s: %d" %(weechat.color("green"), weechat.color("chat"),len(self.req_stack)))
		if self.file_in_process:
			SayToBuffer("WeeLeech", "File in process: %s" %(self.file_in_process))
		SayToBuffer("WeeLeech", "Check history: %s" %(self.check_history))
		SayToBuffer("WeeLeech", "Check for server: %s" %(self.check_nick))
		SayToBuffer("WeeLeech", "Auto request: %s" %(self.auto_request))
		SayToBuffer("WeeLeech", "Start position: %d" %(self.start_pos))
		SayToBuffer("WeeLeech", "Storage list count: %d" %(len(self.req_stack_store)))

def SayToBuffer(the_buffer_name, stufftosay):
	if stufftosay == None or the_buffer_name == None:
		return
	if ':' in the_buffer_name:
		temp = the_buffer_name.split(":")
		chan_name = temp[1]		#chan_name = ".".join(temp)
	else:
		chan_name = the_buffer_name
	cmnd_chan = weechat.buffer_search("", chan_name)
	#print("Channel Name: %s" %(chan_name))
	the_buffer_handle = FindBuffer(chan_name)
	if not the_buffer_handle:
		the_buffer_handle = OpenBuffer(chan_name)
	weechat.prnt(the_buffer_handle, stufftosay)
	return

def ListBuild(base_name, the_chan):
	if the_chan == None:
		SayToBuffer("WeeLeech", "Channel name is required")
		SayToBuffer("WeeLeech", "Command: listbuild <servername> <network.channel>")
		return
	list_name = leechdir + base_name + ".lst"
	totalsize = item_count = 0
	the_data = clean_data = []
	#read file into list
	if os.path.isfile(list_name):
		with open(list_name, "r", encoding="utf-8", errors="ignore") as incoming:
			the_data = incoming.readlines()
		incoming.close()
	else:
		SayToBuffer("WeeLeech", "%s was not found" %(list_name))
		return
	SayToBuffer("WeeLeech", "Processing %s" %(list_name))
	the_data = [x.strip() for x in the_data]	#strip off newlines
	for line in the_data:			#get rid of everything except request lines
		if line.startswith("!"):
			clean_data.append(line)
	SayToBuffer("WeeLeech", "Processed %d records in %s." %(len(the_data), list_name))
	out_name = leechdir + base_name + "_clean.lst"
	with open(out_name, 'w') as outgoing:
		outgoing.write(the_chan + '\n')
		for entry in clean_data:
			outgoing.write(entry + '\n')
		outgoing.close()
	return

def ListSearch(the_list, searchterm):
	add_counter = chk_counter = 0
	#print("ListSearch: with %s" %(the_list)) 
	list_to_search = leechdir + the_list
	if os.path.isfile(list_to_search):
		with open(list_to_search, 'r') as incoming:
			booklist = incoming.readlines()
		serv_chan = booklist.pop(0)
		for line in booklist:
			chk_counter += 1
			if searchterm.lower() in line.lower():
				add_counter = add_counter + 1
				CommandStack.AddRequest([serv_chan.strip(), line.strip()])
		SayToBuffer("WeeLeech", "Searchterm: %s." %(searchterm))
		SayToBuffer("WeeLeech", "%d out of %d entries added to leech list." %(add_counter, chk_counter))
	else:
		SayToBuffer("WeeLeech", "%s was not found. Use ListBuild to create it." %(the_list))
	return

def FindBuffer(the_buffer_name):
	result = weechat.buffer_search("python", the_buffer_name)
	#print("Findbuffer: %s" %(the_buffer_name))
	#print("Result: %s" %(result))
	if result is None:
		return False
	return result

def OpenBuffer(the_buffer_name):
	result = weechat.buffer_new(the_buffer_name,"Input_cb","","WeeLeechClose_cb","")
	return result

def rejoin(data, delimiter=" "):
	""" Rejoins a split string """
	tmpString = ""
	for each in data:
		tmpString += each + delimiter
	tmpString = tmpString.strip()
	return tmpString

def ShowHelp():
	SayToBuffer("WeeLeech", "Command Stack Help")
	SayToBuffer("WeeLeech", "/wl add <!server> <filename>")
	SayToBuffer("WeeLeech", "    Add a file to the queue. MUST be used in server's channel.")
	SayToBuffer("WeeLeech", "/wl del [0]         Integer position of request in stack")
	SayToBuffer("WeeLeech", "/wl list            List requests in the stack")
	SayToBuffer("WeeLeech", "/wl clearstack      Clear the current stack.")
	SayToBuffer("WeeLeech", "/wl req [0]         Request an entry from the stack")
	SayToBuffer("WeeLeech", "    req alone will request the current startpos which defaults to 0.")
	SayToBuffer("WeeLeech", "/wl save            Save current stack to disk")
	SayToBuffer("WeeLeech", "/wl autoreq         Enable/disable auto-requesting")
	SayToBuffer("WeeLeech", "/wl auto            Enable/disable auto-requesting")
	SayToBuffer("WeeLeech", "/wl startpos        Start position for auto request")
	SayToBuffer("WeeLeech", "/wl resetq          Moves stuck request to storage list")
	SayToBuffer("WeeLeech", "/wl cycle           Moves current request to end of list")
	SayToBuffer("WeeLeech", "/wl recycle         Re-requests current file")
	SayToBuffer("WeeLeech", "/wl find [term]     Find matches in current req list")

	SayToBuffer("WeeLeech", "/wl fixhist         Convert '_' to ' ' in history file filenames")
	SayToBuffer("WeeLeech", "    Disabled by default, read script, line 360")
	SayToBuffer("WeeLeech", "/wl chkhist         Toggle checking of the history file")
	SayToBuffer("WeeLeech", "/wl chknick         Toggle checking of the server present in channel")

	SayToBuffer("WeeLeech", "/wl store <0>       Transfers request to the storage list")
	SayToBuffer("WeeLeech", "/wl [sl] storelist       List stored requests")
	SayToBuffer("WeeLeech", "/wl [us] unstore [0]     Return request to main list")
	SayToBuffer("WeeLeech", "/wl [sp] storepaste [0]  Paste stored request into buffer input line")
	SayToBuffer("WeeLeech", "    request is removed from storage. Script auto switches to channel.")

	SayToBuffer("WeeLeech", "/wl import <file> <server.channel>")
	SayToBuffer("WeeLeech", "    Import <file> for request in <server.channel>")
	SayToBuffer("WeeLeech", "/wl [lb] listbuild <server> <ircserver.#channel>")
	SayToBuffer("WeeLeech", "    Build search list for a server. Rename downloaded list to <server>.lst first")

	SayToBuffer("WeeLeech", "/wl [ls] listsearch <server> <searchterm>")
	SayToBuffer("WeeLeech", "    Search <server> list for <searchterm>. Auto pasted into request list.")
	SayToBuffer("WeeLeech", "    <server> can be <all> to search all lists. Duplicates are skipped.")

	SayToBuffer("WeeLeech", "/wl [ll] listlists       List the filelists in weeleechdir")

	SayToBuffer("WeeLeech", "In the WeeLeech buffer  /wl is optional")
	return

def Grabber_cb(data, buffer, args):
	"""Callback for /grab command."""
	new_items = 0
	working_list = []
	search_term = args
	own_lines = weechat.hdata_pointer(weechat.hdata_get('buffer'), buffer, 'own_lines')
	if own_lines:
		line = weechat.hdata_pointer(weechat.hdata_get('lines'), own_lines, 'first_line')
		hdata_line = weechat.hdata_get('line')
		hdata_line_data = weechat.hdata_get('line_data')
		while line:
			data = weechat.hdata_pointer(hdata_line, line, 'data')
			if data:
				msg = cstrip(weechat.hdata_string(hdata_line_data, data, 'message'))
				msg = msg.strip()
				if msg.startswith('!'):
					temp = msg.lower()
					if search_term.lower() in temp:
						working_list.append(msg)
			line = weechat.hdata_move(hdata_line, line, 1)
	if working_list:
		the_buff = weechat.current_buffer()
		buf_name = weechat.buffer_get_string(the_buff, 'name')
		for entry in working_list:
			entry = entry.strip()
			if not "/" in entry:
				if CommandStack.AddRequest([buf_name, entry.strip()]):
					new_items = new_items + 1
	weechat.prnt(buffer, "Grabber: %d entries found.  %d entries added" %(len(working_list),new_items))
	return weechat.WEECHAT_RC_OK

def NickGrabber_cb(data, buffer, args):
	"""Callback for /gbnick command."""
	new_items = 0
	working_list = []
	search_nick = args
	own_lines = weechat.hdata_pointer(weechat.hdata_get('buffer'), buffer, 'own_lines')
	if own_lines:
		line = weechat.hdata_pointer(weechat.hdata_get('lines'), own_lines, 'first_line')
		hdata_line = weechat.hdata_get('line')
		hdata_line_data = weechat.hdata_get('line_data')
		while line:
			data = weechat.hdata_pointer(hdata_line, line, 'data')
			if data:
				nick = cstrip(weechat.hdata_string(hdata_line_data, data, 'prefix'))
				if nick.lower() == search_nick.lower():
					msg = cstrip(weechat.hdata_string(hdata_line_data, data, 'message'))
					msg = msg.strip()
					if msg.startswith('!'):
						working_list.append(msg)
			line = weechat.hdata_move(hdata_line, line, 1)
	if working_list:
		the_buff = weechat.current_buffer()
		buf_name = weechat.buffer_get_string(the_buff, 'name')
		for entry in working_list:
			entry = entry.strip()
			if not "/" in entry:
				if CommandStack.AddRequest([buf_name, entry.strip()]):
					new_items = new_items + 1
	weechat.prnt(buffer, "NickGrabber: %d entries found.  %d entries added" %(len(working_list),new_items))
	return weechat.WEECHAT_RC_OK

def cstrip(text):
	"""Use weechat color strip on text."""
	return weechat.string_remove_color(text, '')

def JunkFunction(blah, blahblah):
	CommandStack.ReqCmnd(None)
	return weechat.WEECHAT_RC_OK

def ResetQueue():
	CommandStack.ReQueue()

def FileRecv_cb(data, signal, signal_data):
	weechat.infolist_next(signal_data)
	status = weechat.infolist_string(signal_data, 'status_string')
	filename = weechat.infolist_string(signal_data, 'filename')
	local_filename = weechat.infolist_string(signal_data, 'local_filename')
	size = weechat.infolist_string(signal_data, 'size')
	remote_nick = weechat.infolist_string(signal_data, 'remote_nick')
	direction = weechat.infolist_string(signal_data, 'type_string')
	if direction == "file_recv_active":
		if status == "failed":
			if CommandStack.file_in_process:
				CommandStack.ReQueue()
		if status == "done":
			CommandStack.UpdateHistory(filename)
			SayToBuffer("WeeLeech", "Recieved: " + filename)
			CommandStack.file_in_process = []
			if CommandStack.auto_request:
				pause_hook = weechat.hook_timer(1000 * auto_req_timer, 0, 1, "JunkFunction", "")
			else:
				SayToBuffer("WeeLeech", "Autoreq is disabled.")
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
	#weechat.unhook(mainhook)
	#weechat.unhook(grabhook)
	#weechat.unhook(xferhook)
	#weechat.unhook(ngrabhook)
	#weechat.buffer_close(buffer)
	return weechat.WEECHAT_RC_OK

def CommandProcess(buffer, command_line):
	valid_args = ["add", "del", "list", "clearstack", "req", "save", "auto", "strip",
				"sort", "import", "startpos", "autoreq", "chkhist", "chknick", 
				"resetq", "status", "stat", "store", "unstore", "us", "storelist", 
				"sl", "storepaste", "sp", "limit", "listbuild", "lb", "listsearch",
				"ls", "listlists", "ll", "recycle", "cycle", "find", "nostrip", 
				"storeclear", "sc"]
	if command_line[0].isnumeric():
		CommandStack.ReqCmnd(int(command_line[0]))
		return weechat.WEECHAT_RC_OK
	command = command_line[0].lower()
	if not command in valid_args:
		ShowHelp()
		SayToBuffer("WeeLeech", "WeeLeech: Not a valid command: {0}".format(command))
		return weechat.WEECHAT_RC_OK
	if command == "add" and len(command_line) > 1:
		junk = str(rejoin(command_line[1:]))
		the_buff = weechat.current_buffer()
		buf_name = weechat.buffer_get_string(the_buff, 'name')
		CommandStack.AddRequest([buf_name, junk])
	elif command == "del" and len(command_line) > 1:
		CommandStack.DelCmd(int(command_line[1]))
	elif command == "clearstack":
		CommandStack.ClearStack()
	elif command == "autoreq" or command == "auto":
		if CommandStack.auto_request == False:
			CommandStack.auto_request = True
			SayToBuffer("WeeLeech", "WeeLeech: Autoreq enabled")
		else:
			CommandStack.auto_request = False
			SayToBuffer("WeeLeech", "WeeLeech: Autoreq disabled")
	elif command == "chkhist":
		CommandStack.SetHistCheck()
	elif command== "chknick":
		CommandStack.SetNickCheck()
	elif command == "status" or command == "stat":
		CommandStack.Status()
	elif command == "cycle":
		CommandStack.CycleReqList()
	elif command == "recycle":
		CommandStack.ReCycleReq()
	elif command == "find" and len(command_line) > 1:
		the_search_term = command_line[1:]
		CommandStack.FindInList(the_search_term)
	elif command== "nostrip":                         
		if len(command_line) < 1:
			SayToBuffer("WeeLeech", "WeeLeech: Nostrip requires 1 argument.")
			SayToBuffer("WeeLeech", "WeeLeech: extension to keep")
			return
		CommandStack.NotStripTerm(command_line[1])
	elif command== "strip":
		if len(command_line) < 1:
			SayToBuffer("WeeLeech", "WeeLeech: Strip requires 1 argument.")
			SayToBuffer("WeeLeech", "WeeLeech: extension to strip")
			return
		if command_line[1].startswith("."):
			CommandStack.StripExtension(command_line[1])
		else:
			CommandStack.StripTerm(command_line[1:])
	elif command == "import":
		if len(command_line) < 2:
			SayToBuffer("WeeLeech", "WeeLeech: Import requires 2 arguments.")
			SayToBuffer("WeeLeech", "WeeLeech: 1: file to open  2: channel to use (server.#channel)")
			return
		else:
			file_to_open = leechdir + command_line[1]
			the_chan = command_line[2].lower()
		if os.path.isfile((file_to_open)):
			SayToBuffer("WeeLeech", "WeeLeech: File was found.")
			with open(file_to_open, 'r') as infile:
				book_list = infile.readlines()
				infile.close()
			for entry in book_list:
				CommandStack.AddRequest([the_chan, entry.strip()])
			SayToBuffer("WeeLeech", "WeeLeech: Imported %d entries." %(len(book_list)))
		else:
			SayToBuffer("WeeLeech", "WeeLeech: File was not found.")
			SayToBuffer("WeeSearch", "Unzip/unrar file first. Rename file for ease.")
			SayToBuffer("Move file to /weechat/python/weeleechdata directory.")
	elif command == "startpos":
		which_one = 0
		if len(command_line) == 2:
			which_one = int(command_line[1])
		CommandStack.SetStart(which_one)
	elif command == 'limit':
		if len(command_line) == 2:
			which_one = int(command_line[1])
			CommandStack.list_limit = which_one
		else:
			if CommandStack.list_limit_toggle:
				CommandStack.list_limit_toggle = False
			else:
				CommandStack.list_limit_toggle = True
	elif command == "sort":
		CommandStack.SortStack()
	elif command == "list":
		CommandStack.ViewStack()
	elif command == "req":
		which_one = None
		if len(command_line) == 2:
			which_one = int(command_line[1])
		CommandStack.ReqCmnd(which_one)
	elif command == "save":
		CommandStack.SaveStack()
	elif command == "resetq":
		CommandStack.ReQueue()
		
	elif command == "storereq":
		which_one = 0
		if len(command_line) == 2:
			which_one = int(command_line[1])
		to_return = CommandStack.req_stack_store.pop(whichone)
		CommandStack.req_stack.append(to_return)
		SayToBuffer("WeeLeech", "Store: Returning %1 to request stack." %(to_return[1]))

	elif command == "storepaste" or command == "sp":
		if CommandStack.req_stack_store:
			which_one = 0
			if len(command_line) == 2:
				which_one = int(command_line[1])
			to_paste = CommandStack.req_stack_store.pop(which_one)
			if ':' in to_paste[0]:
				temp = to_paste[0].split(":")
				chan_name = ".".join(temp)
			else:
				chan_name = to_paste[0]
			cmnd_chan = weechat.buffer_search("", chan_name)
			SayToBuffer("WeeLeech", "Store: Pasting %s.to %s" %(to_paste[1],chan_name))
			weechat.command(cmnd_chan, "/input insert " + to_paste[1])
			weechat.command(cmnd_chan, "/buffer " + chan_name)
		else:
			SayToBuffer("WeeLeech", "Storage is empty.")
	elif command == "storelist" or command == "sl":
		SayToBuffer("WeeLeech", "Storage: List of %d stored entries." %(len(CommandStack.req_stack_store)))
		if CommandStack.req_stack_store:
			for counter, entry in enumerate(CommandStack.req_stack_store):
				if entry:
					SayToBuffer("WeeLeech", "Stored: (%d) - %s." %(counter, entry[1]))
		else:
			SayToBuffer("WeeLeech", "Storage is empty.")
	elif command == "store":
		which_one = 0
		if len(command_line) == 2:
			which_one = int(command_line[1])
			if not CommandStack.req_stack:
				SayToBuffer("WeeLeech", "Request stack empty.")
			elif which_one > len(CommandStack.req_stack):
				SayToBuffer("WeeLeech", "Request out of range.")
			else:
				the_item = CommandStack.req_stack.pop(which_one)
				SayToBuffer("WeeLeech", "Store: %s moved to storage list." %(the_item[1]))
				CommandStack.req_stack_store.append(the_item)
				CommandStack.SaveStore()
	elif command == "unstore":
		if not CommandStack.req_stack_store:
			SayToBuffer("WeeLeech", "Store: Storage list is empty.")
			return
		which_one = 0
		if len(command_line) == 2:
			if command_line[1] == "all":
				the_item = CommandStack.UnStoreAll()
			else:
				which_one = int(command_line[1]) - 1
				the_item = CommandStack.DelStore(which_one)
				SayToBuffer("WeeLeech", "Unstore: %s returned to main Queue." %(the_item))
				CommandStack.req_stack.append(the_item)
		else:
			the_item = CommandStack.DelStore(0)
			SayToBuffer("WeeLeech", "Unstore: %s returned to main Queue." %(the_item))
			CommandStack.req_stack.append(the_item)
		CommandStack.SaveStore()
	elif command == "listsearch" or command == "ls":
		if len(command_line) > 2:
			if command_line[1] == "all":
#				print("In all")
				list_of_lists = []
				list_of_files = os.listdir(leechdir)
#				print(list_of_files)
				if list_of_files:
					for entry in list_of_files:
						if "_clean.lst" in entry:
							list_of_lists.append(entry)
				else:
					SayToBuffer("WeeLeech", "No list files found. Request and download some.")
				if list_of_lists:
#					print(list_of_lists)
					for the_list in list_of_lists:
						SayToBuffer("WeeLeech", "Searching: %s" %(the_list))
						searchterm = " ".join(command_line[2:])
						ListSearch(the_list, searchterm)
			else:
				searchterm = " ".join(command_line[2:])
				ListSearch(command_line[1] + "_clean.lst", searchterm)
	elif command == "listlists" or command == "ll":
		list_of_lists = []
		list_of_files = os.listdir(leechdir)
		if list_of_files:
			SayToBuffer("WeeLeech", "Filelists found:")
			for entry in list_of_files:
				if "_clean.lst" in entry:
					list_of_lists.append(entry)
			list_of_lists = sorted(list_of_lists)
			for entry in list_of_lists:
				SayToBuffer("WeeLeech", entry)
		else:
			SayToBuffer("WeeSearch", "No list files found. Request and download some.")
			SayToBuffer("WeeSearch", "Unzip/unrar file fist. Rename file for ease.")
			SayToBuffer("Move file to /weechat/python/weeleechdata directory.")
			SayToBuffer("WeeSearch", "No list files found. Request and download some.")
	elif command == "listbuild" or command == "lb":
		if len(command_line) == 3:
			ListBuild(command_line[1], command_line[2])
	else:
		SayToBuffer("WeeLeech", "Command not documented. Fix this shit.")
	return weechat.WEECHAT_RC_OK

def RemoteControl_cb(data, signal, signal_data):
	weechat.infolist_next(signal_data)
	the_message = weechat.infolist_string(signal_data, 'message')
	the_sender = weechat.infolist_string(signal_data, 'nick')
	trash = the_message.split()
	password = trash[0]
	
	if password != "fuckoffanddie":
		return weechat.WEECHAT_EAT_ALL
	command = trash[1]
	if len(trash) > 2:
		argument = ' '.join(trash[2:])
	if command == "grab" and argument:
		command_out = '/gb ' + argument
		weechat.command("#ebooks", command_out)
	elif command == "chan" and argument:
		command_out = '/buffer ' + argument
		weechat.command("", command_out)
	return weechat.WEECHAT_RC_OK

CommandStack = Stack()

#counted_save_counter = 0

#def CountedSaveFunction():
#	if CommandStack.auto_request:
#		CommandStack.SaveStack()

#timed_save_hook = weechat.hook_timer(1000 * timed_save_timer, 0, 0, "TimerSaveFunction", "")


mainhook = weechat.hook_command("wl", "", "", "", "", "WeeLeech_cb", "")
grabhook = weechat.hook_command("gb", "", "", "", "", "Grabber_cb", "")
ngrabhook = weechat.hook_command("gbnick", "", "", "", "", "NickGrabber_cb", "")
xferhook = weechat.hook_signal("xfer_ended", "FileRecv_cb", "")
#weechat.hook_signal("irc_pv", "RemoteControl_cb", "")
