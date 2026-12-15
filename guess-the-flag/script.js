// Apaga sessionStorage
sessionStorage.clear()

// Carregar sons
const somPerder = new Audio("./Audio/somPerder.wav")
const somGanhar = new Audio("./Audio/somGanhar.wav")

// Lista de bandeiras: JSON -> listas
const json = '[{"nome_pais":"Afghanistan","sigla":"AF"},{"nome_pais":"South Africa","sigla":"ZA"},{"nome_pais":"Albania","sigla":"AL"},{"nome_pais":"Germany","sigla":"DE"},{"nome_pais":"Andorra","sigla":"AD"},{"nome_pais":"Angola","sigla":"AO"},{"nome_pais":"Anguilla","sigla":"AI"},{"nome_pais":"Antarctica","sigla":"AQ"},{"nome_pais":"Antigua & Barbuda","sigla":"AG"},{"nome_pais":"Saudi Arabia","sigla":"SA"},{"nome_pais":"Algeria","sigla":"DZ"},{"nome_pais":"Argentina","sigla":"AR"},{"nome_pais":"Armenia","sigla":"AM"},{"nome_pais":"Aruba","sigla":"AW"},{"nome_pais":"Australia","sigla":"AU"},{"nome_pais":"Austria","sigla":"AT"},{"nome_pais":"Azerbaijan","sigla":"AZ"},{"nome_pais":"Bahamas","sigla":"BS"},{"nome_pais":"Bahrain","sigla":"BH"},{"nome_pais":"Bangladesh","sigla":"BD"},{"nome_pais":"Barbados","sigla":"BB"},{"nome_pais":"Belarus","sigla":"BY"},{"nome_pais":"Belgium","sigla":"BE"},{"nome_pais":"Belize","sigla":"BZ"},{"nome_pais":"Benin","sigla":"BJ"},{"nome_pais":"Bermuda","sigla":"BM"},{"nome_pais":"Bolivia","sigla":"BO"},{"nome_pais":"Bosnia & Herzegovina","sigla":"BA"},{"nome_pais":"Botswana","sigla":"BW"},{"nome_pais":"Brazil","sigla":"BR"},{"nome_pais":"Brunei","sigla":"BN"},{"nome_pais":"Bulgaria","sigla":"BG"},{"nome_pais":"Burkina Faso","sigla":"BF"},{"nome_pais":"Burundi","sigla":"BI"},{"nome_pais":"Bhutan","sigla":"BT"},{"nome_pais":"Cabo Verde","sigla":"CV"},{"nome_pais":"Cameroon","sigla":"CM"},{"nome_pais":"Cambodia","sigla":"KH"},{"nome_pais":"Canada","sigla":"CA"},{"nome_pais":"Kazakhstan","sigla":"KZ"},{"nome_pais":"Chad","sigla":"TD"},{"nome_pais":"Chile","sigla":"CL"},{"nome_pais":"China","sigla":"CN"},{"nome_pais":"Cyprus","sigla":"CY"},{"nome_pais":"Singapore","sigla":"SG"},{"nome_pais":"Colombia","sigla":"CO"},{"nome_pais":"Comoros","sigla":"KM"},{"nome_pais":"Congo","sigla":"CG"},{"nome_pais":"North Korea","sigla":"KP"},{"nome_pais":"South Korea","sigla":"KR"},{"nome_pais":"Ivory Coast","sigla":"CI"},{"nome_pais":"Costa Rica","sigla":"CR"},{"nome_pais":"Croatia","sigla":"HR"},{"nome_pais":"Cuba","sigla":"CU"},{"nome_pais":"Curaçao","sigla":"CW"},{"nome_pais":"Denmark","sigla":"DK"},{"nome_pais":"Djibouti","sigla":"DJ"},{"nome_pais":"Dominica","sigla":"DM"},{"nome_pais":"Egypt","sigla":"EG"},{"nome_pais":"El Salvador","sigla":"SV"},{"nome_pais":"United Arab Emirates","sigla":"AE"},{"nome_pais":"Ecuador","sigla":"EC"},{"nome_pais":"Eritrea","sigla":"ER"},{"nome_pais":"Slovakia","sigla":"SK"},{"nome_pais":"Slovenia","sigla":"SI"},{"nome_pais":"Spain","sigla":"ES"},{"nome_pais":"United States","sigla":"US"},{"nome_pais":"Estonia","sigla":"EE"},{"nome_pais":"Ethiopia","sigla":"ET"},{"nome_pais":"Fiji","sigla":"FJ"},{"nome_pais":"Philippines","sigla":"PH"},{"nome_pais":"Finland","sigla":"FI"},{"nome_pais":"France","sigla":"FR"},{"nome_pais":"Gabon","sigla":"GA"},{"nome_pais":"Gambia","sigla":"GM"},{"nome_pais":"Ghana","sigla":"GH"},{"nome_pais":"Georgia","sigla":"GE"},{"nome_pais":"Gibraltar","sigla":"GI"},{"nome_pais":"United Kingdom","sigla":"GB"},{"nome_pais":"Grenada","sigla":"GD"},{"nome_pais":"Greece","sigla":"GR"},{"nome_pais":"Greenland","sigla":"GL"},{"nome_pais":"Guam","sigla":"GU"},{"nome_pais":"Guatemala","sigla":"GT"},{"nome_pais":"Guernsey","sigla":"GG"},{"nome_pais":"Guyana","sigla":"GY"},{"nome_pais":"French Guiana","sigla":"GF"},{"nome_pais":"Guinea","sigla":"GN"},{"nome_pais":"Equatorial Guinea","sigla":"GQ"},{"nome_pais":"Guinea-Bissau","sigla":"GW"},{"nome_pais":"Haiti","sigla":"HT"},{"nome_pais":"Netherlands","sigla":"NL"},{"nome_pais":"Honduras","sigla":"HN"},{"nome_pais":"Hong Kong","sigla":"HK"},{"nome_pais":"Hungary","sigla":"HU"},{"nome_pais":"Yemen","sigla":"YE"},{"nome_pais":"Ascension Island","sigla":"AC"},{"nome_pais":"Isle of Man","sigla":"IM"},{"nome_pais":"Christmas Island","sigla":"CX"},{"nome_pais":"Pitcairn Islands","sigla":"PN"},{"nome_pais":"Åland Islands","sigla":"AX"},{"nome_pais":"Cayman Islands","sigla":"KY"},{"nome_pais":"Cocos (Keeling) Islands","sigla":"CC"},{"nome_pais":"Cook Islands","sigla":"CK"},{"nome_pais":"Faroe Islands","sigla":"FO"},{"nome_pais":"South Georgia and the South Sandwich Islands","sigla":"GS"},{"nome_pais":"Falkland Islands","sigla":"FK"},{"nome_pais":"Northern Mariana Islands","sigla":"MP"},{"nome_pais":"Marshall Islands","sigla":"MH"},{"nome_pais":"Norfolk Island","sigla":"NF"},{"nome_pais":"Solomon Islands","sigla":"SB"},{"nome_pais":"Seychelles","sigla":"SC"},{"nome_pais":"Tokelau","sigla":"TK"},{"nome_pais":"Turks & Caicos Islands","sigla":"TC"},{"nome_pais":"U.S. Virgin Islands","sigla":"VI"},{"nome_pais":"British Virgin Islands","sigla":"VG"},{"nome_pais":"India","sigla":"IN"},{"nome_pais":"Indonesia","sigla":"ID"},{"nome_pais":"Iran","sigla":"IR"},{"nome_pais":"Iraq","sigla":"IQ"},{"nome_pais":"Ireland","sigla":"IE"},{"nome_pais":"Iceland","sigla":"IS"},{"nome_pais":"Israel","sigla":"IL"},{"nome_pais":"Italy","sigla":"IT"},{"nome_pais":"Jamaica","sigla":"JM"},{"nome_pais":"Japan","sigla":"JP"},{"nome_pais":"Jersey","sigla":"JE"},{"nome_pais":"Jordan","sigla":"JO"},{"nome_pais":"Kiribati","sigla":"KI"},{"nome_pais":"Kosovo","sigla":"XK"},{"nome_pais":"Kuwait","sigla":"KW"},{"nome_pais":"Laos","sigla":"LA"},{"nome_pais":"Lesotho","sigla":"LS"},{"nome_pais":"Latvia","sigla":"LV"},{"nome_pais":"Lebanon","sigla":"LB"},{"nome_pais":"Liberia","sigla":"LR"},{"nome_pais":"Libya","sigla":"LY"},{"nome_pais":"Liechtenstein","sigla":"LI"},{"nome_pais":"Lithuania","sigla":"LT"},{"nome_pais":"Luxembourg","sigla":"LU"},{"nome_pais":"Macau","sigla":"MO"},{"nome_pais":"North Macedonia","sigla":"MK"},{"nome_pais":"Madagascar","sigla":"MG"},{"nome_pais":"Malaysia","sigla":"MY"},{"nome_pais":"Malawi","sigla":"MW"},{"nome_pais":"Maldives","sigla":"MV"},{"nome_pais":"Mali","sigla":"ML"},{"nome_pais":"Malta","sigla":"MT"},{"nome_pais":"Morocco","sigla":"MA"},{"nome_pais":"Martinique","sigla":"MQ"},{"nome_pais":"Mauritius","sigla":"MU"},{"nome_pais":"Mauritania","sigla":"MR"},{"nome_pais":"Mayotte","sigla":"YT"},{"nome_pais":"Mexico","sigla":"MX"},{"nome_pais":"Micronesia","sigla":"FM"},{"nome_pais":"Mozambique","sigla":"MZ"},{"nome_pais":"Moldova","sigla":"MD"},{"nome_pais":"Monaco","sigla":"MC"},{"nome_pais":"Mongolia","sigla":"MN"},{"nome_pais":"Montenegro","sigla":"ME"},{"nome_pais":"Montserrat","sigla":"MS"},{"nome_pais":"Myanmar (Burma)","sigla":"MM"},{"nome_pais":"Namibia","sigla":"NA"},{"nome_pais":"Nauru","sigla":"NR"},{"nome_pais":"Nepal","sigla":"NP"},{"nome_pais":"Nicaragua","sigla":"NI"},{"nome_pais":"Niger","sigla":"NE"},{"nome_pais":"Nigeria","sigla":"NG"},{"nome_pais":"Niue","sigla":"NU"},{"nome_pais":"Norway","sigla":"NO"},{"nome_pais":"New Caledonia","sigla":"NC"},{"nome_pais":"New Zealand","sigla":"NZ"},{"nome_pais":"Oman","sigla":"OM"},{"nome_pais":"Caribbean Netherlands","sigla":"BQ"},{"nome_pais":"Palau","sigla":"PW"},{"nome_pais":"Palestine","sigla":"PS"},{"nome_pais":"Panama","sigla":"PA"},{"nome_pais":"Papua New Guinea","sigla":"PG"},{"nome_pais":"Pakistan","sigla":"PK"},{"nome_pais":"Paraguay","sigla":"PY"},{"nome_pais":"Peru","sigla":"PE"},{"nome_pais":"French Polynesia","sigla":"PF"},{"nome_pais":"Poland","sigla":"PL"},{"nome_pais":"Puerto Rico","sigla":"PR"},{"nome_pais":"Portugal","sigla":"PT"},{"nome_pais":"Qatar","sigla":"QA"},{"nome_pais":"Kenya","sigla":"KE"},{"nome_pais":"Kyrgyzstan","sigla":"KG"},{"nome_pais":"Central African Republic","sigla":"CF"},{"nome_pais":"DR Congo","sigla":"CD"},{"nome_pais":"Dominican Republic","sigla":"DO"},{"nome_pais":"Czechia","sigla":"CZ"},{"nome_pais":"Romania","sigla":"RO"},{"nome_pais":"Rwanda","sigla":"RW"},{"nome_pais":"Russia","sigla":"RU"},{"nome_pais":"Western Sahara","sigla":"EH"},{"nome_pais":"American Samoa","sigla":"AS"},{"nome_pais":"Samoa","sigla":"WS"},{"nome_pais":"San Marino","sigla":"SM"},{"nome_pais":"Saint Helena","sigla":"SH"},{"nome_pais":"Saint Lucia","sigla":"LC"},{"nome_pais":"Saint Barthélemy","sigla":"BL"},{"nome_pais":"Saint Kitts and Nevis","sigla":"KN"},{"nome_pais":"Saint Martin","sigla":"MF"},{"nome_pais":"Sint Maarten","sigla":"SX"},{"nome_pais":"São Tomé and Príncipe","sigla":"ST"},{"nome_pais":"Saint Vincent and the Grenadines","sigla":"VC"},{"nome_pais":"Senegal","sigla":"SN"},{"nome_pais":"Sierra Leone","sigla":"SL"},{"nome_pais":"Serbia","sigla":"RS"},{"nome_pais":"Syria","sigla":"SY"},{"nome_pais":"Somalia","sigla":"SO"},{"nome_pais":"Sri Lanka","sigla":"LK"},{"nome_pais":"Eswatini","sigla":"SZ"},{"nome_pais":"Sudan","sigla":"SD"},{"nome_pais":"South Sudan","sigla":"SS"},{"nome_pais":"Sweden","sigla":"SE"},{"nome_pais":"Switzerland","sigla":"CH"},{"nome_pais":"Suriname","sigla":"SR"},{"nome_pais":"Tajikistan","sigla":"TJ"},{"nome_pais":"Thailand","sigla":"TH"},{"nome_pais":"Taiwan","sigla":"TW"},{"nome_pais":"Tanzania","sigla":"TZ"},{"nome_pais":"British Indian Ocean Territory","sigla":"IO"},{"nome_pais":"French Southern Territories","sigla":"TF"},{"nome_pais":"Timor-Leste","sigla":"TL"},{"nome_pais":"Togo","sigla":"TG"},{"nome_pais":"Tonga","sigla":"TO"},{"nome_pais":"Trinidad & Tobago","sigla":"TT"},{"nome_pais":"Tristan da Cunha","sigla":"TA"},{"nome_pais":"Tunisia","sigla":"TN"},{"nome_pais":"Turkmenistan","sigla":"TM"},{"nome_pais":"Türkiye","sigla":"TR"},{"nome_pais":"Tuvalu","sigla":"TV"},{"nome_pais":"Ukraine","sigla":"UA"},{"nome_pais":"Uganda","sigla":"UG"},{"nome_pais":"Uruguay","sigla":"UY"},{"nome_pais":"Uzbekistan","sigla":"UZ"},{"nome_pais":"Vanuatu","sigla":"VU"},{"nome_pais":"Vatican City","sigla":"VA"},{"nome_pais":"Venezuela","sigla":"VE"},{"nome_pais":"Vietnam","sigla":"VN"},{"nome_pais":"Wallis & Futuna","sigla":"WF"},{"nome_pais":"Zambia","sigla":"ZM"},{"nome_pais":"Zimbabwe","sigla":"ZW"}]'
const objeto = JSON.parse(json)

const paises = []
const siglas = []
/* Preencher arrays 'paises' e 'siglas' com o json */
for (let obj of objeto) {
	paises.push(obj.nome_pais)
}
for (let obj of objeto) {
	siglas.push(obj.sigla)
}

// Variáveis
let band0 = document.querySelector("img#Band0")
let band1 = document.querySelector("img#Band1")
let band2 = document.querySelector("img#Band2")
let band3 = document.querySelector("img#Band3")
let nomePais = document.querySelector("span#NomePais")
let result = document.querySelector("p#Resultado")

let radioButtons = document.getElementsByTagName("input")
let images = document.querySelectorAll("#Imgs img")
let botaoJogar = document.querySelector("button#Jogar")

// Botão de jogar acionado por tecla 'enter'
window.addEventListener("keydown", function(event) {
	if (event.defaultPrevented) {
		return; // Se o event já foi processado, não faça nada
	}
	
	switch (event.key) {
		case "Enter":
			botaoJogar.click()
			break;
		
		case "1":
			radioButtons[0].click()
			break;
		
		case "2":
			radioButtons[1].click()
			break;
		
		case "3":
			radioButtons[2].click()
			break;
		
		case "4":
			radioButtons[3].click()
			break;
	
		default:
			return; // Sai quando nenhuma tecla válida é pressionada
	}

	// Cancela a ação default para evitar que ela ocorra duas vezes
	event.preventDefault()
}, true)

// Pontuação da sessão
let spanPontos = document.querySelector("span#Pontos")
sessionStorage.setItem("Pontos", 0) // Pontuação inicial é 0
spanPontos.innerHTML = "0"

// Pontuação máxima
let spanMaxPontos = document.querySelector("span#MaxPontos")
if (localStorage.getItem("MaxPontos") === null) { // Se ainda não houver uma pontuação máxima ...
	localStorage.setItem("MaxPontos", 0) // ... define ela como 0
	spanMaxPontos.innerHTML = "0"
} else {
	spanMaxPontos.innerHTML = localStorage.getItem("MaxPontos")
}

	
function jogar() {
	// Apaga os seguintes pares de sessionStorage e p#Resultado
	sessionStorage.removeItem("Abreviacao")
	sessionStorage.removeItem("Posicao")
	result.innerHTML = "-"
	
	// Ativa os radiobuttons
	for (rb of radioButtons) {
		rb.removeAttribute("disabled")
		rb.classList.remove("Intocavel")
	}
	// Ativa os cliques nas imagens
	for (img of images) {
		img.classList.remove("Intocavel")
	}
	
	// Desativa o botão de jogar
	botaoJogar.setAttribute("disabled", true)
	botaoJogar.classList.add("Intocavel")

	// Sorteio de 4 países únicos
	const bandeirasUnicas = []
	while (bandeirasUnicas.length < 4) {
		let sigla = siglas[Math.floor(Math.random() * siglas.length)] // Escolhe alguma sigla em [siglas]
		
		if (bandeirasUnicas.indexOf(sigla) === -1) { // Se a sigla não estiver dentro de [bandeirasUnicas] ...
			bandeirasUnicas.push(sigla) // ... adiciona. Se estiver, ignora
		}
	}
	
	// Escolhe o país certo e salva durante a sessão
	let posBandeiraCerta = Math.floor(Math.random() * bandeirasUnicas.length)
	sessionStorage.setItem("Abreviacao", bandeirasUnicas[posBandeiraCerta]) // Abreviação certa
	sessionStorage.setItem("Posicao", posBandeiraCerta) // Posição da certa

	// *MUDAR DEPOIS* Mostra a abreviatura do país certo
	let pais = paises[siglas.indexOf(sessionStorage.getItem("Abreviacao"))]
	nomePais.innerHTML = `${pais}`
	
	band0.src = `flags/${bandeirasUnicas[0]}.svg`
	band1.src = `flags/${bandeirasUnicas[1]}.svg`
	band2.src = `flags/${bandeirasUnicas[2]}.svg`
	band3.src = `flags/${bandeirasUnicas[3]}.svg`
}

function adivinhar(posChuteBandeira) {
	// Desativa os radiobuttons
	for (rb of radioButtons) {
		rb.setAttribute("disabled", true)
		rb.checked = false
		rb.classList.add("Intocavel")
	}
	// Desativa o clique nas imagens
	for (img of images) {
		img.classList.add("Intocavel")
	}
	
	let posBandeiraSorteada = Number(sessionStorage.getItem("Posicao"))
	if (posChuteBandeira === posBandeiraSorteada) {
		somGanhar.currentTime = 0;
		somGanhar.play()

		result.style.color = "green"
		result.innerHTML = "CORRECT! :)"
		
		// Aumenta a pontuação da partida e altera span#Pontos
		let pts = Number(sessionStorage.getItem("Pontos"))
		pts += 1
		sessionStorage.setItem("Pontos", pts)
		spanPontos.innerHTML = sessionStorage.getItem("Pontos")
		
		// Aumenta a pontuação máxima se ela for superada
		if (localStorage.getItem("MaxPontos") < pts) {
			localStorage.setItem("MaxPontos", pts)
		}

		setTimeout(jogar, 1000); // Joga de novo
		// document.getElementById("Timer").innerHTML = `<img src="./Images/timer.svg" alt="Timer">
		// <p id="NovaRodada"></p>` // Mostra o relógio e o parágrafo
		// showNextRound(1);        // Mostra o timer até a nova jogada
	} else {
		somPerder.currentTime = 0;
		somPerder.play()

		result.style.color = "red"
		result.innerHTML = `WRONG! :( The right flag was number ${posBandeiraSorteada + 1}`
		
		// Define a nova pontuação máxima em span#MaxPontos
		spanMaxPontos.innerHTML = localStorage.getItem("MaxPontos")
		
		// Apaga a pontuação e altera span#Pontos
		sessionStorage.setItem("Pontos", 0)
		spanPontos.innerHTML = "0"
		
		// Apaga os seguintes pares de sessionStorage
		sessionStorage.removeItem("Abreviacao")
		sessionStorage.removeItem("Posicao")

		// Ativa o botão de jogar
		botaoJogar.removeAttribute("disabled")
		botaoJogar.classList.remove("Intocavel")
	}

	function showNextRound(time, callback) {
		callback = callback || function(){};
		var int = setInterval(function() {
			document.getElementById("NovaRodada").innerHTML = `${time}s`;
			time-- || (clearInterval(int), callback(), document.querySelector("#Timer").innerHTML = "");
		}, 1000);
	}
}