// import React, { useState } from 'react'; // Commented out for browser-side Babel standalone compatibility

// List of the 14 main actors who played Doctor Who
const doctorActors = [
    "William Hartnell", "Patrick Troughton", "Jon Pertwee", "Tom Baker",
    "Peter Davison", "Colin Baker", "Sylvester McCoy", "Paul McGann",
    "Christopher Eccleston", "David Tennant", "Matt Smith", "Peter Capaldi",
    "Jodie Whittaker", "Ncuti Gatwa"
];

// Main App component for the Whovian Degrees game
const App = () => {
    const [startActor, setStartActor] = React.useState(''); // State for the starting actor input
    const [targetDoctor, setTargetDoctor] = React.useState(''); // State for the selected target Doctor
    const [connectionPath, setConnectionPath] = React.useState(''); // State to display the found connection path
    const [loading, setLoading] = React.useState(false); // State for loading indicator
    const [message, setMessage] = React.useState(''); // State for general messages/errors
    const [mode, setMode] = React.useState('one'); // 'one' = a single Doctor, 'all' = every Doctor
    const [allResults, setAllResults] = React.useState(null); // Result of linking to every Doctor

    const portalUrl = React.useMemo(() => {
        if (typeof window !== 'undefined') {
            const h = window.location.hostname;
            if (h === 'localhost' || h === '127.0.0.1' || h === '0.0.0.0' || h.startsWith('192.168.') || h.startsWith('10.')) {
                return `http://${h}:8080`;
            }
        }
        return 'https://trivial-things.onrender.com';
    }, []);

    /**
     * Handles the "Find Connection" form submission.
     * Calls the LLM to find a path between the start actor and the target Doctor.
     */
    const findConnection = async (e) => {
        if (e) e.preventDefault(); // Prevent default form submission behavior

        if (mode === 'all') {
            findAllConnections();
            return;
        }

        if (!startActor.trim() || !targetDoctor.trim()) {
            setMessage('Please enter a starting actor and select a target Doctor.');
            return;
        }

        setLoading(true); // Show loading indicator
        setConnectionPath(''); // Clear previous path
        setAllResults(null);
        setMessage(''); // Clear previous messages

        try {
            // Call the backend API instead of the external AI service directly
            const response = await fetch('/api/connect', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ startActor, targetDoctor })
            });

            const result = await response.json();

            if (!response.ok) {
                throw new Error(result.error || `HTTP error! status: ${response.status}`);
            }

            if (result.connectionPath) {
                setConnectionPath(result.connectionPath);
            } else {
                setMessage('Could not find a connection. Please try again or with different actors.');
            }
        } catch (error) {
            console.error('Error fetching connection:', error);
            setMessage(`An error occurred while trying to find the connection: ${error.message || 'Please try again.'}`);
        } finally {
            setLoading(false); // Hide loading indicator
        }
    };

    /**
     * Tries to link the starting actor to every Doctor, with the fewest steps for each.
     */
    const findAllConnections = async () => {
        if (!startActor.trim()) {
            setMessage('Please enter a starting actor.');
            return;
        }

        setLoading(true);
        setConnectionPath('');
        setAllResults(null);
        setMessage('');

        try {
            const response = await fetch('/api/connect-all', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ startActor })
            });
            const result = await response.json();
            if (!response.ok) {
                throw new Error(result.error || `HTTP error! status: ${response.status}`);
            }
            setAllResults(result);
        } catch (error) {
            console.error('Error fetching connections:', error);
            setMessage(`An error occurred while trying to find the connections: ${error.message || 'Please try again.'}`);
        } finally {
            setLoading(false);
        }
    };

    const changeMode = (newMode) => {
        setMode(newMode);
        setConnectionPath('');
        setAllResults(null);
        setMessage('');
    };

    const canSubmit = mode === 'all' ? !!startActor.trim() : !!(startActor.trim() && targetDoctor.trim());

    /**
     * Resets the game state.
     */
    const resetGame = () => {
        setStartActor('');
        setTargetDoctor('');
        setConnectionPath('');
        setAllResults(null);
        setMessage('');
        setLoading(false);
    };

    return (
        <div className="min-h-screen bg-gradient-to-br from-purple-900 to-indigo-900 text-white font-inter flex flex-col">
            <a
                href="#main-content"
        className="sr-only focus:not-sr-only focus:absolute focus:top-4 focus:left-4 focus:z-[100] focus:px-4 focus:py-2 focus:bg-purple-600 focus:text-white focus:rounded-md focus:font-semibold focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-offset-gray-900 focus:ring-white shadow-lg"
            >
                Skip to main content
            </a>
            <nav className="bg-gray-900 text-white px-6 py-3 flex justify-between items-center text-sm border-b border-purple-800" aria-label="Trivial Things">
                <span className="font-bold text-gray-100">Trivial Things</span>
                <a
                    href={portalUrl}
                    className="bg-purple-600 hover:bg-purple-700 text-white px-3 py-1.5 rounded-md font-semibold transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-purple-400 focus-visible:ring-offset-2 focus-visible:ring-offset-gray-900"
                >
                    <span aria-hidden="true">← </span>All apps
                </a>
            </nav>

            <main id="main-content" tabIndex={-1} className="flex-1 p-4 sm:p-8 flex items-center justify-center focus:outline-none">
                <div className="bg-gray-800 bg-opacity-70 backdrop-blur-md p-6 sm:p-10 rounded-xl shadow-2xl w-full max-w-3xl border border-purple-700">
                    <h1 className="text-3xl sm:text-4xl font-extrabold text-center mb-6 text-purple-300">
                        Whovian Degrees
                    </h1>
                    <p className="text-center text-purple-200 mb-8 max-w-prose mx-auto">
                        Discover the interconnectedness of actors! Find a path from any actor to one of the 14 main Doctors in six steps or fewer, or see if they link to all of them.
                    </p>

                    <form onSubmit={findConnection} className="space-y-6">
                        <fieldset className="flex justify-center" disabled={loading}>
                            <legend className="sr-only">Link to</legend>
                            <div className="inline-flex rounded-lg border border-purple-600 overflow-hidden">
                                {[['one', 'One Doctor'], ['all', 'All Doctors']].map(([value, label]) => (
                                    <label
                                        key={value}
                                        className={`px-4 py-2 cursor-pointer font-semibold text-sm focus-within:ring-2 focus-within:ring-purple-400 ${mode === value ? 'bg-purple-600 text-white' : 'bg-gray-700 text-purple-200 hover:bg-gray-600'}`}
                                    >
                                        <input
                                            type="radio"
                                            name="mode"
                                            value={value}
                                            checked={mode === value}
                                            onChange={() => changeMode(value)}
                                            className="sr-only"
                                        />
                                        {label}
                                    </label>
                                ))}
                            </div>
                        </fieldset>

                        <div className="space-y-4">
                            <div>
                                <label htmlFor="startActor" className="block text-purple-200 text-sm font-medium mb-2">
                                    Starting Actor:
                                </label>
                                <input
                                    type="text"
                                    id="startActor"
                                    value={startActor}
                                    onChange={(e) => setStartActor(e.target.value)}
                                    disabled={loading}
                                    placeholder="e.g., Tom Hanks"
                                    className="w-full p-3 rounded-md bg-gray-700 border border-purple-600 focus:ring-2 focus:ring-purple-400 focus:border-transparent outline-none text-white placeholder-gray-400 disabled:opacity-50 disabled:cursor-not-allowed"
                                />
                            </div>

                            {mode === 'one' && (
                            <div>
                                <label htmlFor="targetDoctor" className="block text-purple-200 text-sm font-medium mb-2">
                                    Target Doctor:
                                </label>
                                <select
                                    id="targetDoctor"
                                    value={targetDoctor}
                                    onChange={(e) => setTargetDoctor(e.target.value)}
                                    disabled={loading}
                                    className="w-full p-3 rounded-md bg-gray-700 border border-purple-600 focus:ring-2 focus:ring-purple-400 focus:border-transparent outline-none text-white disabled:opacity-50 disabled:cursor-not-allowed"
                                >
                                    <option value="" disabled>Select a Doctor</option>
                                    {doctorActors.map((doctor) => (
                                        <option key={doctor} value={doctor}>
                                            {doctor}
                                        </option>
                                    ))}
                                </select>
                            </div>
                            )}
                            {mode === 'all' && (
                                <p className="text-sm text-purple-200">
                                    We'll try to link this actor to all {doctorActors.length} Doctors, using the fewest connections we can find for each.
                                </p>
                            )}
                        </div>

                        <div className="flex flex-col sm:flex-row justify-center gap-4 mb-8">
                            <button
                                type="submit"
                                disabled={loading || !canSubmit}
                                aria-busy={loading}
                                title={canSubmit ? (mode === 'all' ? 'Link to All Doctors' : 'Find Connection') : (mode === 'all' ? 'Please enter an actor to link to every Doctor' : 'Please enter an actor and select a Doctor to find a connection')}
                                className="w-full sm:w-auto px-6 py-3 flex items-center justify-center gap-2 bg-purple-600 hover:bg-purple-700 text-white font-bold rounded-lg shadow-lg transition duration-300 ease-in-out transform hover:scale-105 disabled:opacity-50 disabled:cursor-not-allowed focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-purple-400 focus-visible:ring-offset-2 focus-visible:ring-offset-gray-800"
                            >
                                {loading ? (
                                    <>
                                        <svg className="animate-spin -ml-1 h-5 w-5 text-white" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" aria-hidden="true">
                                            <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                                            <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                                        </svg>
                                        {mode === 'all' ? 'Linking to every Doctor...' : 'Finding Connection...'}
                                    </>
                                ) : (
                                    mode === 'all' ? 'Link to All Doctors' : 'Find Connection'
                                )}
                            </button>
                            <button
                                type="button"
                                onClick={resetGame}
                                disabled={loading}
                                className="w-full sm:w-auto px-6 py-3 bg-gray-600 hover:bg-gray-700 text-white font-bold rounded-lg shadow-lg transition duration-300 ease-in-out transform hover:scale-105 disabled:opacity-50 disabled:cursor-not-allowed focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-gray-400 focus-visible:ring-offset-2 focus-visible:ring-offset-gray-800"
                            >
                                Reset
                            </button>
                        </div>
                    </form>

                    {message && (
                        <div className="bg-red-800 bg-opacity-50 p-3 rounded-md mb-6 text-red-200 text-center" role="alert">
                            {message}
                        </div>
                    )}

                    {connectionPath && (
                        <div className="bg-gray-700 bg-opacity-50 p-5 rounded-lg border border-purple-600 shadow-inner mt-6" role="status" aria-live="polite">
                            <h2 className="text-xl font-semibold text-purple-300 mb-3">Connection Found!</h2>
                            <p className="whitespace-pre-wrap text-purple-100 leading-relaxed">
                                {connectionPath}
                            </p>
                        </div>
                    )}

                    {allResults && (
                        <div className="bg-gray-700 bg-opacity-50 p-5 rounded-lg border border-purple-600 shadow-inner mt-6" role="status" aria-live="polite">
                            <h2 className="text-xl font-semibold text-purple-300 mb-2">
                                {allResults.allLinked
                                    ? `Yes! ${allResults.startActor} links to all ${allResults.totalDoctors} Doctors`
                                    : `${allResults.startActor} links to ${allResults.linkedCount} of ${allResults.totalDoctors} Doctors`}
                            </h2>
                            {allResults.linkedCount > 0 && (
                                <p className="text-purple-200 mb-4">
                                    {allResults.totalDegrees} connection{allResults.totalDegrees === 1 ? '' : 's'} in total
                                    {' '}(average {(allResults.totalDegrees / allResults.linkedCount).toFixed(1)} per Doctor linked).
                                </p>
                            )}
                            <ul className="space-y-3">
                                {allResults.results.map((r) => (
                                    <li key={r.doctor} className="bg-gray-800 bg-opacity-60 rounded-md p-3">
                                        <details>
                                            <summary className="cursor-pointer flex justify-between items-center gap-2">
                                                <span className="font-semibold text-purple-100">{r.doctor}</span>
                                                <span className={`text-sm font-semibold px-2 py-0.5 rounded ${r.found ? 'bg-green-700 text-green-100' : 'bg-red-800 text-red-100'}`}>
                                                    {r.found ? `${r.degrees} step${r.degrees === 1 ? '' : 's'}` : 'No link found'}
                                                </span>
                                            </summary>
                                            {r.found ? (
                                                <ol className="list-decimal list-inside mt-2 text-purple-100 space-y-1">
                                                    {r.steps.map((step, i) => (
                                                        <li key={i}>
                                                            {step.actor} was in <em>{step.project}</em> with {step.coStar}.
                                                        </li>
                                                    ))}
                                                </ol>
                                            ) : (
                                                <p className="mt-2 text-purple-200">No path within six steps was found.</p>
                                            )}
                                        </details>
                                    </li>
                                ))}
                            </ul>
                        </div>
                    )}
                </div>
            </main>
        </div>
    );
};

// export default App; // Commented out for browser-side Babel standalone compatibility
