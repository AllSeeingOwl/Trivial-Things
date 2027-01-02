// import React, { useState } from 'react'; // Commented out for browser-side Babel standalone compatibility

// List of the 14 main actors who played Doctor Who
const doctorActors = ["William Hartnell", "Patrick Troughton", "Jon Pertwee", "Tom Baker", "Peter Davison", "Colin Baker", "Sylvester McCoy", "Paul McGann", "Christopher Eccleston", "David Tennant", "Matt Smith", "Peter Capaldi", "Jodie Whittaker", "Ncuti Gatwa"];

// How a step or a Doctor's path fared when checked against TMDB
const CHECK_STYLES = {
  verified: {
    label: 'Checked on TMDB',
    className: 'bg-green-800 text-green-100'
  },
  corrected: {
    label: 'Corrected by TMDB',
    className: 'bg-blue-800 text-blue-100'
  },
  unverified: {
    label: 'Not confirmed',
    className: 'bg-yellow-800 text-yellow-100'
  }
};
const CheckBadge = ({
  status
}) => {
  const style = CHECK_STYLES[status];
  if (!style) return null;
  return /*#__PURE__*/React.createElement("span", {
    className: `ml-2 text-xs font-semibold px-1.5 py-0.5 rounded whitespace-nowrap ${style.className}`
  }, style.label);
};

// Where a path came from: worked out from IMDb's data, or suggested by the AI
const SOURCE_LABELS = {
  imdb: 'Shortest path in IMDb\'s cast lists.',
  gemini: 'Suggested by Google Gemini.',
  claude: 'Suggested by Claude (Anthropic).'
};

// The path from the starting actor to one Doctor, step by step
const PathSteps = ({
  result
}) => {
  if (!result.found) {
    return /*#__PURE__*/React.createElement("p", {
      className: "mt-2 text-purple-200"
    }, "No path within six steps was found.");
  }
  return /*#__PURE__*/React.createElement(React.Fragment, null, /*#__PURE__*/React.createElement("ol", {
    className: "list-decimal list-inside mt-2 text-purple-100 space-y-2"
  }, result.steps.map((step, i) => /*#__PURE__*/React.createElement("li", {
    key: i
  }, step.actor, " was in", ' ', step.check && step.check.tmdbUrl ? /*#__PURE__*/React.createElement("a", {
    href: step.check.tmdbUrl,
    target: "_blank",
    rel: "noopener noreferrer",
    className: "italic underline text-purple-200 hover:text-white"
  }, step.project) : /*#__PURE__*/React.createElement("em", null, step.project), ' ', "with ", step.coStar, ".", step.check && /*#__PURE__*/React.createElement(CheckBadge, {
    status: step.check.status
  }), step.check && step.check.note && /*#__PURE__*/React.createElement("span", {
    className: "block text-sm text-purple-300 ml-5"
  }, step.check.note)))), result.note && /*#__PURE__*/React.createElement("p", {
    className: "mt-2 text-sm text-yellow-200"
  }, result.note), SOURCE_LABELS[result.source] && /*#__PURE__*/React.createElement("p", {
    className: "mt-2 text-xs text-purple-300"
  }, SOURCE_LABELS[result.source]));
};
const stepsLabel = r => r.found ? `${r.degrees} step${r.degrees === 1 ? '' : 's'}` : 'No link found';

// Main App component for the Whovian Degrees game
const App = () => {
  const [startActor, setStartActor] = React.useState(''); // State for the starting actor input
  const [targetDoctor, setTargetDoctor] = React.useState(''); // State for the selected target Doctor
  const [singleResult, setSingleResult] = React.useState(null); // Result of linking to one Doctor
  const [loading, setLoading] = React.useState(false); // State for loading indicator
  const [message, setMessage] = React.useState(''); // State for general messages/errors
  const [mode, setMode] = React.useState('one'); // 'one' = a single Doctor, 'all' = every Doctor
  const [allResults, setAllResults] = React.useState(null); // Result of linking to every Doctor
  const [aiOptions, setAiOptions] = React.useState([]); // AI services the server can ask
  const [ai, setAi] = React.useState(''); // The chosen AI ('' = the server's default)

  // Ask which AI services are set up; a choice is shown only when there is more than one.
  React.useEffect(() => {
    let cancelled = false;
    fetch('/api/ai-options').then(response => response.ok ? response.json() : null).then(data => {
      if (cancelled || !data || !Array.isArray(data.providers)) return;
      setAiOptions(data.providers);
      setAi(data.default || '');
    }).catch(() => {});
    return () => {
      cancelled = true;
    };
  }, []);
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
  const findConnection = async e => {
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
    setSingleResult(null); // Clear previous path
    setAllResults(null);
    setMessage(''); // Clear previous messages

    try {
      // Call the backend API instead of the external AI service directly
      const response = await fetch('/api/connect', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          startActor,
          targetDoctor,
          ai: ai || undefined
        })
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(result.error || `HTTP error! status: ${response.status}`);
      }
      if (result.result) {
        setSingleResult(result);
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
    setSingleResult(null);
    setAllResults(null);
    setMessage('');
    try {
      const response = await fetch('/api/connect-all', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          startActor,
          ai: ai || undefined
        })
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
  const changeMode = newMode => {
    setMode(newMode);
    setSingleResult(null);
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
    setSingleResult(null);
    setAllResults(null);
    setMessage('');
    setLoading(false);
  };
  return /*#__PURE__*/React.createElement("div", {
    className: "min-h-screen bg-gradient-to-br from-purple-900 to-indigo-900 text-white font-inter flex flex-col"
  }, /*#__PURE__*/React.createElement("a", {
    href: "#main-content",
    className: "sr-only focus:not-sr-only focus:absolute focus:top-4 focus:left-4 focus:z-[100] focus:px-4 focus:py-2 focus:bg-purple-600 focus:text-white focus:rounded-md focus:font-semibold focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-offset-gray-900 focus:ring-white shadow-lg"
  }, "Skip to main content"), /*#__PURE__*/React.createElement("nav", {
    className: "bg-gray-900 text-white px-6 py-3 flex flex-wrap gap-2 justify-between items-center text-sm border-b border-purple-800",
    "aria-label": "Trivial Things"
  }, /*#__PURE__*/React.createElement("span", {
    className: "font-bold text-gray-100"
  }, "Trivial Things"), /*#__PURE__*/React.createElement("div", {
    className: "flex items-center gap-4"
  }, /*#__PURE__*/React.createElement("a", {
    href: "https://github.com/AllSeeingOwl/Trivial-Things",
    className: "text-gray-300 hover:text-white underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-purple-400 focus-visible:ring-offset-2 focus-visible:ring-offset-gray-900"
  }, "Source code"), /*#__PURE__*/React.createElement("a", {
    href: portalUrl,
    className: "bg-purple-600 hover:bg-purple-700 text-white px-3 py-1.5 rounded-md font-semibold transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-purple-400 focus-visible:ring-offset-2 focus-visible:ring-offset-gray-900"
  }, /*#__PURE__*/React.createElement("span", {
    "aria-hidden": "true"
  }, "\u2190 "), "All apps"))), /*#__PURE__*/React.createElement("main", {
    id: "main-content",
    tabIndex: -1,
    className: "flex-1 p-4 sm:p-8 flex items-center justify-center focus:outline-none"
  }, /*#__PURE__*/React.createElement("div", {
    className: "bg-gray-800 bg-opacity-70 backdrop-blur-md p-6 sm:p-10 rounded-xl shadow-2xl w-full max-w-3xl border border-purple-700"
  }, /*#__PURE__*/React.createElement("h1", {
    className: "text-3xl sm:text-4xl font-extrabold text-center mb-6 text-purple-300"
  }, "Whovian Degrees"), /*#__PURE__*/React.createElement("p", {
    className: "text-center text-purple-200 mb-8 max-w-prose mx-auto"
  }, "Discover the interconnectedness of actors! Find a path from any actor to one of the 14 main Doctors in six steps or fewer, or see if they link to all of them."), /*#__PURE__*/React.createElement("form", {
    onSubmit: findConnection,
    className: "space-y-6"
  }, /*#__PURE__*/React.createElement("fieldset", {
    className: "flex justify-center",
    disabled: loading
  }, /*#__PURE__*/React.createElement("legend", {
    className: "sr-only"
  }, "Link to"), /*#__PURE__*/React.createElement("div", {
    className: "inline-flex rounded-lg border border-purple-600 overflow-hidden"
  }, [['one', 'One Doctor'], ['all', 'All Doctors']].map(([value, label]) => /*#__PURE__*/React.createElement("label", {
    key: value,
    className: `px-4 py-2 cursor-pointer font-semibold text-sm focus-within:ring-2 focus-within:ring-purple-400 ${mode === value ? 'bg-purple-600 text-white' : 'bg-gray-700 text-purple-200 hover:bg-gray-600'}`
  }, /*#__PURE__*/React.createElement("input", {
    type: "radio",
    name: "mode",
    value: value,
    checked: mode === value,
    onChange: () => changeMode(value),
    className: "sr-only"
  }), label)))), /*#__PURE__*/React.createElement("div", {
    className: "space-y-4"
  }, /*#__PURE__*/React.createElement("div", null, /*#__PURE__*/React.createElement("label", {
    htmlFor: "startActor",
    className: "block text-purple-200 text-sm font-medium mb-2"
  }, "Starting Actor:"), /*#__PURE__*/React.createElement("input", {
    type: "text",
    id: "startActor",
    value: startActor,
    onChange: e => setStartActor(e.target.value),
    disabled: loading,
    placeholder: "e.g., Tom Hanks",
    className: "w-full p-3 rounded-md bg-gray-700 border border-purple-600 focus:ring-2 focus:ring-purple-400 focus:border-transparent outline-none text-white placeholder-gray-400 disabled:opacity-50 disabled:cursor-not-allowed"
  })), mode === 'one' && /*#__PURE__*/React.createElement("div", null, /*#__PURE__*/React.createElement("label", {
    htmlFor: "targetDoctor",
    className: "block text-purple-200 text-sm font-medium mb-2"
  }, "Target Doctor:"), /*#__PURE__*/React.createElement("select", {
    id: "targetDoctor",
    value: targetDoctor,
    onChange: e => setTargetDoctor(e.target.value),
    disabled: loading,
    className: "w-full p-3 rounded-md bg-gray-700 border border-purple-600 focus:ring-2 focus:ring-purple-400 focus:border-transparent outline-none text-white disabled:opacity-50 disabled:cursor-not-allowed"
  }, /*#__PURE__*/React.createElement("option", {
    value: "",
    disabled: true
  }, "Select a Doctor"), doctorActors.map(doctor => /*#__PURE__*/React.createElement("option", {
    key: doctor,
    value: doctor
  }, doctor)))), aiOptions.length > 1 && /*#__PURE__*/React.createElement("div", null, /*#__PURE__*/React.createElement("label", {
    htmlFor: "aiChoice",
    className: "block text-purple-200 text-sm font-medium mb-2"
  }, "AI to ask when IMDb's cast lists don't link them:"), /*#__PURE__*/React.createElement("select", {
    id: "aiChoice",
    value: ai,
    onChange: e => setAi(e.target.value),
    disabled: loading,
    className: "w-full p-3 rounded-md bg-gray-700 border border-purple-600 focus:ring-2 focus:ring-purple-400 focus:border-transparent outline-none text-white disabled:opacity-50 disabled:cursor-not-allowed"
  }, aiOptions.map(option => /*#__PURE__*/React.createElement("option", {
    key: option.id,
    value: option.id
  }, option.name)))), mode === 'all' && /*#__PURE__*/React.createElement("p", {
    className: "text-sm text-purple-200"
  }, "We'll try to link this actor to all ", doctorActors.length, " Doctors, using the fewest connections we can find for each.")), /*#__PURE__*/React.createElement("div", {
    className: "flex flex-col sm:flex-row justify-center gap-4 mb-8"
  }, /*#__PURE__*/React.createElement("button", {
    type: "submit",
    disabled: loading || !canSubmit,
    "aria-busy": loading,
    title: canSubmit ? mode === 'all' ? 'Link to All Doctors' : 'Find Connection' : mode === 'all' ? 'Please enter an actor to link to every Doctor' : 'Please enter an actor and select a Doctor to find a connection',
    className: "w-full sm:w-auto px-6 py-3 flex items-center justify-center gap-2 bg-purple-600 hover:bg-purple-700 text-white font-bold rounded-lg shadow-lg transition duration-300 ease-in-out transform hover:scale-105 disabled:opacity-50 disabled:cursor-not-allowed focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-purple-400 focus-visible:ring-offset-2 focus-visible:ring-offset-gray-800"
  }, loading ? /*#__PURE__*/React.createElement(React.Fragment, null, /*#__PURE__*/React.createElement("svg", {
    className: "animate-spin -ml-1 h-5 w-5 text-white",
    xmlns: "http://www.w3.org/2000/svg",
    fill: "none",
    viewBox: "0 0 24 24",
    "aria-hidden": "true"
  }, /*#__PURE__*/React.createElement("circle", {
    className: "opacity-25",
    cx: "12",
    cy: "12",
    r: "10",
    stroke: "currentColor",
    strokeWidth: "4"
  }), /*#__PURE__*/React.createElement("path", {
    className: "opacity-75",
    fill: "currentColor",
    d: "M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"
  })), mode === 'all' ? 'Linking to every Doctor...' : 'Finding Connection...') : mode === 'all' ? 'Link to All Doctors' : 'Find Connection'), /*#__PURE__*/React.createElement("button", {
    type: "button",
    onClick: resetGame,
    disabled: loading,
    className: "w-full sm:w-auto px-6 py-3 bg-gray-600 hover:bg-gray-700 text-white font-bold rounded-lg shadow-lg transition duration-300 ease-in-out transform hover:scale-105 disabled:opacity-50 disabled:cursor-not-allowed focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-gray-400 focus-visible:ring-offset-2 focus-visible:ring-offset-gray-800"
  }, "Reset"))), loading && /*#__PURE__*/React.createElement("p", {
    className: "text-center text-sm text-purple-200 mt-4 mb-6"
  }, mode === 'all' ? 'Checking all 14 Doctors can take a minute or more. Hang on…' : 'This can take up to a minute. Hang on…'), message && /*#__PURE__*/React.createElement("div", {
    className: "bg-red-800 bg-opacity-50 p-3 rounded-md mb-6 text-red-200 text-center",
    role: "alert"
  }, message), singleResult && /*#__PURE__*/React.createElement("div", {
    className: "bg-gray-700 bg-opacity-50 p-5 rounded-lg border border-purple-600 shadow-inner mt-6",
    role: "status",
    "aria-live": "polite"
  }, /*#__PURE__*/React.createElement("h2", {
    className: "text-xl font-semibold text-purple-300 mb-1"
  }, singleResult.result.found ? `Connection found: ${stepsLabel(singleResult.result)} to ${singleResult.result.doctor}` : `No connection found to ${singleResult.result.doctor}`), singleResult.result.found && singleResult.tmdbChecked && /*#__PURE__*/React.createElement("p", {
    className: "text-sm text-purple-200"
  }, singleResult.result.verification === 'verified' ? 'Every step was confirmed on TMDB.' : 'Some steps could not be confirmed on TMDB, so treat this path with caution.'), /*#__PURE__*/React.createElement(PathSteps, {
    result: singleResult.result
  })), allResults && /*#__PURE__*/React.createElement("div", {
    className: "bg-gray-700 bg-opacity-50 p-5 rounded-lg border border-purple-600 shadow-inner mt-6",
    role: "status",
    "aria-live": "polite"
  }, /*#__PURE__*/React.createElement("h2", {
    className: "text-xl font-semibold text-purple-300 mb-2"
  }, allResults.tmdbChecked ? allResults.allVerified ? `Yes! ${allResults.startActor} links to all ${allResults.totalDoctors} Doctors` : `${allResults.startActor} links to ${allResults.verifiedCount} of ${allResults.totalDoctors} Doctors` : allResults.allLinked ? `Yes! ${allResults.startActor} links to all ${allResults.totalDoctors} Doctors` : `${allResults.startActor} links to ${allResults.linkedCount} of ${allResults.totalDoctors} Doctors`), allResults.tmdbChecked && /*#__PURE__*/React.createElement("p", {
    className: "text-sm text-purple-200 mb-1"
  }, "Paths with every step confirmed on TMDB: ", allResults.verifiedCount, ".", allResults.linkedCount > allResults.verifiedCount && ` ${allResults.linkedCount - allResults.verifiedCount} more suggested but not confirmed.`), allResults.linkedCount > 0 && /*#__PURE__*/React.createElement("p", {
    className: "text-purple-200 mb-4"
  }, allResults.totalDegrees, " connection", allResults.totalDegrees === 1 ? '' : 's', " in total", ' ', "(average ", (allResults.totalDegrees / allResults.linkedCount).toFixed(1), " per Doctor linked)."), /*#__PURE__*/React.createElement("ul", {
    className: "space-y-3"
  }, allResults.results.map(r => /*#__PURE__*/React.createElement("li", {
    key: r.doctor,
    className: "bg-gray-800 bg-opacity-60 rounded-md p-3"
  }, /*#__PURE__*/React.createElement("details", null, /*#__PURE__*/React.createElement("summary", {
    className: "cursor-pointer flex justify-between items-center gap-2"
  }, /*#__PURE__*/React.createElement("span", {
    className: "font-semibold text-purple-100"
  }, r.doctor), /*#__PURE__*/React.createElement("span", {
    className: "flex items-center"
  }, /*#__PURE__*/React.createElement("span", {
    className: `text-sm font-semibold px-2 py-0.5 rounded ${r.found ? 'bg-green-700 text-green-100' : 'bg-red-800 text-red-100'}`
  }, stepsLabel(r)), r.found && r.verification === 'unverified' && /*#__PURE__*/React.createElement(CheckBadge, {
    status: "unverified"
  }))), /*#__PURE__*/React.createElement(PathSteps, {
    result: r
  })))))), /*#__PURE__*/React.createElement("footer", {
    className: "mt-8 flex flex-col items-center gap-2 text-center text-xs text-gray-400"
  }, /*#__PURE__*/React.createElement("a", {
    href: "https://www.themoviedb.org/",
    target: "_blank",
    rel: "noopener noreferrer",
    className: "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-purple-400 rounded"
  }, /*#__PURE__*/React.createElement("img", {
    src: "/static/img/tmdb-logo.svg",
    alt: "The Movie Database (TMDB)",
    className: "h-4 w-auto"
  })), /*#__PURE__*/React.createElement("p", null, "Paths are worked out from IMDb's cast lists where possible, otherwise suggested by", ' ', aiOptions.some(o => o.id === 'claude') ? aiOptions.length > 1 ? 'Google Gemini or Claude (Anthropic)' : 'Claude (Anthropic)' : 'Google Gemini', ", and checked against TMDB.", ' ', "Information courtesy of", ' ', /*#__PURE__*/React.createElement("a", {
    href: "https://www.imdb.com/",
    target: "_blank",
    rel: "noopener noreferrer",
    className: "underline hover:text-gray-200"
  }, "IMDb"), ' ', "(personal, non-commercial use).", ' ', "This product uses the TMDB API but is not endorsed or certified by TMDB.")))));
};

// export default App; // Commented out for browser-side Babel standalone compatibility
// Mounts the app. Compiled with App.jsx into static/js/app.js by tools/frontend/build.sh.
const root = ReactDOM.createRoot(document.getElementById('root'));
root.render(/*#__PURE__*/React.createElement(App, null));
