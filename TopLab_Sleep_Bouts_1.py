'''
These import statements are references to external code libraries, you can import them in whole or in part, and you can rename the module for your own purposes

"import numpy as np" for example gives access to the "numpy" module via the name "np" in this script. 
"import os" however just imports everything in the os library, keeping the "os" name. 

For example, if you google how to check the filename of something in python you'll get pointed to https://docs.python.org/2/library/os.path.html
"os.path" tells you that there's something called "path" in the "os" module that you can use.
'''
import numpy as np
import math
import sys
import os
import pathlib
import itertools

'''
	argv is a list containing the arguments including the script name, so for example: "python script.py 1 2 3" would have argv = [script.py, 1, 2, 3]
	the list members can be accessed by index using argv[index], so argv[1] will give us the first input after the script name, or the filename
'''
if len(sys.argv) != 2:
    print("You need to specify exactly 1 argument:\n  python Something.py filename")
    sys.exit()

filename = sys.argv[1]
'''
	There might be a typo in the input, here we check that the input actually refers to an existing file
'''
if not os.path.exists(filename):
	print(f'File {filename} was not found. Quitting')
	sys.exit()

'''
	The "numpy" library gives us an easy way to access large tables of data, we'll use it to load the input file into a numpy.array type (inputData)

	The function genfromtxt contains more optional parameters than we're using here.

	filename -> the name of the file we're loading
	dtype='str' -> dtype is the "data type," since the data isn't just numbers, we're telling it to load everything as strings (text)
	delimeter='\t' -> we're loading a file where the columns are tab-separated, but this could be any delimeter token (\t represents a tab). We actually don't need to specify this parameter since it'll split on whitespace by default.
'''
inputData = np.genfromtxt(filename, dtype='str', delimiter='\t')

'''
	The output data will have 2880 rows (minutes in two 24 hour days) and 32 columns
	We have to provide the data type, and it'll be "string," but we also need to specify a maximum length for these strings. "S10" is a string of length 10.
	This should be enough to hold anything we want to output, anything bigger will get truncated.
'''
outputData = np.empty((2880, 32), dtype=object)
outputDataDay = np.empty((1440,32),dtype=object)
outputDataNight = np.empty((1440,32),dtype=object)
#2025-11-12 PeterJ. - Need a dummy table for storing binary activity later, only has to be 1 column wide and we'll overwrite it on each loop iteration
binaryActData = np.empty((2880, 1), dtype=object)
binaryDayData = np.empty((1440, 1), dtype=object)
binaryNightData = np.empty((1440, 1), dtype=object)

'''
	For convenience, we can also split the input data into days. inputData[0:1439] is rows 0 to 1439, inputData[1440:-2] is rows 1440 to one less than the end of the input. This rejects 10:00AM of the third day
'''
inputDay1 = inputData[0:720]
inputGap = [[1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1]]
inputDay2 = inputData[1440:2159]
inputDay = np.concatenate((inputDay1, inputGap, inputDay2), axis=0, casting="same_kind")
inputNight1 = inputData[720:1440]
inputNight2 = inputData[2160:-1]  
inputNight = np.concatenate((inputNight1, inputGap, inputNight2), axis=0, casting="same_kind")

'''
	This is the input file minus file extension, so that we can use it to build the output filenames as we loop through the columns below
'''
baseFilename = os.path.splitext(os.path.basename(filename))[0]

'''
	Now we will process column 10 -> final for the input data, day by day, and spit out a file per column.

	The "shape" of an np.array is of the form (x,y,z,...) where each is element is the number of items for that axis. In our case: (rows, columns)
'''
#2025-11-12 PeterJ. - Need to declare a new index for later, outside of loop.
channelIndex = 0
#the .shape returns the size of the array dimension specified; 1 here means the second dimension i.e. the columns, so inputData.shape[1] returns the number of columns in array inputData
columnsInInputData = inputData.shape[1]
for column in range(10, columnsInInputData):
	columnData = inputData[:,column]
	columnDataDay = inputDay[:,column]
	columnDataNight = inputNight[:,column]
	
	'''The binary activity for all rows in each column goes into the first column of the dummy table.'''
	binaryActData[:,0] = [(1 if int(x) > 0 else 0) for x in columnData]
	binaryDayData[:,0] = [(1 if int(x) > 0 else 0) for x in columnDataDay]
	binaryNightData[:,0] = [(1 if int(x) > 0 else 0) for x in columnDataNight]
	
	'''This complicated code groups the elements of the column by their repeat count, so for example [0, 0, 0, 1, 1, 0, 1, 1, 0, 0] becomes [3, 2, 1, 2, 2]'''
	#2025-11-12 PeterJ. - This is key because it gives us bout size already; where in the original code, it was used to determine the number of ones to place in sequence in a column,
	#here we use it as its magnitude, and just throw the magnitude away if it corresponds to a 0
	sequencesAll = [sum(1 for _ in group) for key,group in itertools.groupby(binaryActData[:,0] > 0)]
	sequencesDay = [sum(1 for _ in group) for key,group in itertools.groupby(binaryDayData[:,0] > 0)]
	sequencesNight = [sum(1 for _ in group) for key,group in itertools.groupby(binaryNightData[:,0] > 0)]
	
	'''We're defining a function which takes the above sequences and writes '1' or '0' into the targeted column of our output according to the rule that 5 or more 1s in a row is sleep'''
	def writeSleepSequencesToOutput(sequences, columnOfBinaryData, targetColumn, refData, output):
		index = 0
		#sequence here is just a variable name called later. Like saying "for x in y", only here, y is the input from the 1st argument of the def
		for sequence in sequences:
			writeData = False
			'''Check if we have 5 in a row of "something"'''
			if (int(sequence) >= 5):
				'''Now check if it's a '0' by peeking at the element in the binary activity column at index'''
				if refData[index,columnOfBinaryData] == 0:
					writeData = True
			#this used to be "write ones for however many indices are required" which looked like: outputData[index:(index+sequence),targetColumn] = 1 if writeData else 0
			output[index,targetColumn] = sequence if writeData else 0

			'''Advance the index by the repetition count of the current element'''
			index = index + sequence

	'''Calling the above function on our two sequences'''
	writeSleepSequencesToOutput(sequencesAll, 0, channelIndex, binaryActData, outputData)
	writeSleepSequencesToOutput(sequencesDay, 0, channelIndex, binaryDayData, outputDataDay)
	writeSleepSequencesToOutput(sequencesNight, 0, channelIndex, binaryNightData, outputDataNight)
	channelIndex = channelIndex + 1
	
	'''The column number 10 corresponds to channel 1, so we take column-9 for the filename'''
	#2025-11-12 PeterJ. - commented out the below to avoid generating a bunch of files
	#np.savetxt(f'{baseFilename}_Channel{column - 9}.csv', outputData, fmt='%s', delimiter=',')
	
#Can't get rid of 0 before None, must get rid of all Nones
cleanOutput = np.where(outputData != None, outputData, 0)
cleanDay = np.where(outputDataDay != None, outputDataDay, 0)
cleanNight = np.where(outputDataNight != None, outputDataNight, 0)
#Probably kinda pointless to put Nones back after getting rid of them all,
#but changed all zeroes back to Nones so if someone copy-pastes without removing all 0s, Prism graphs won't be affected
naturalOutput = np.where(cleanOutput != 0, cleanOutput, None)
naturalDay = np.where(cleanDay != 0, cleanDay, None)
naturalNight = np.where(cleanNight != 0, cleanNight, None)

#need new array to write sorted values into, putting None at bottom for easier data handling
finalOut = np.empty((2880, 32), dtype=object)
finalDay = np.empty((1440, 32), dtype=object)
finalNight = np.empty((1440, 32), dtype=object)
#cribbing the trick o.g. author used above to write in the new array one column at a time
columnsInOut = naturalOutput.shape[1]
#dirtCol being "dirty column" as in not yet clean
for dirtCol in range(0, columnsInOut):
	dirtColData = naturalOutput[:,dirtCol]
	dirtDay = naturalDay[:,dirtCol]
	dirtNight = naturalNight[:,dirtCol]
	cleanColData = sorted(dirtColData, key=lambda y: (y is None, y))
	cleanColDay = sorted(dirtDay, key=lambda y: (y is None, y))
	cleanColNight = sorted(dirtNight, key=lambda y: (y is None, y))
	finalOut[:,dirtCol] = cleanColData
	finalDay[:,dirtCol] = cleanColDay
	finalNight[:,dirtCol] = cleanColNight
	

np.savetxt(f'{baseFilename}_BoutsAll.csv', finalOut, fmt='%s', delimiter=',')
np.savetxt(f'{baseFilename}_BoutsDay.csv', finalDay, fmt='%s', delimiter=',')
np.savetxt(f'{baseFilename}_BoutsNight.csv', finalNight, fmt='%s', delimiter=',')
#below is troubleshooting, comment out when not needed
#np.savetxt(f'{baseFilename}_inputDay.csv', inputDay, fmt='%s', delimiter=',')
#np.savetxt(f'{baseFilename}_inputNight.csv', inputNight, fmt='%s', delimiter=',')


