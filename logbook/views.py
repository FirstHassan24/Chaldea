# We need render for templates, redirect after save, and a helper to fetch by id or 404
from django.shortcuts import render,redirect,get_object_or_404
from django.contrib import messages
#our database model:
from .models import Servant
#our modelForm that matches servant fields:
from .forms import ServantForm
# Import requests library to call the public API
import requests
# Create your views here:
# URL that returns all “nice” servants as JSON (NA region); we’ll filter by name locally
NICE_SERVANTS_URL = "https://api.atlasacademy.io/export/NA/nice_servant.json"
# This view takes a servant name from a POST form, looks it up in the  API, and saves it locally
def import_servant_by_name(request):
    # 1) Only allow POST (so we get data from the form and protect with CSRF)
    if request.method !="POST":
        # If someone GETs this URL, send them back to the list
        return redirect("servant-list")
            
    # 2) Read the servant name the user typed from the form or return an empty string:
    query_name = request.POST.get("query_name","").strip()
    # 3) If nothing was typed, nudge and return
    if not query_name:
        messages.error(request,"Please enter a servant name.")
        return redirect("servant-list")
    #use try for code that might fail:
    try:
        # 4) Call the Atlas Academy servants(all from NA region)
        resp = requests.get(NICE_SERVANTS_URL,timeout=20)
        # 5) Raise an error if the HTTP status wasn’t 200
        resp.raise_for_status()
        # 6) Parse JSON into Python (list of dicts)
        data = resp.json()
    except Exception as e:
        # 7) If the API call failed, show a friendly message and go back
        messages.error(request,f"API error:{e}")
        return redirect("servant-list")
    # 8) Try to find a servant whose name matches (case-insensitive “contains”)
    match = None
    q_lower = query_name.lower()
    for s in data:
        # 9) Get the name safely; skip if missing
        name = s.get("name")
        if not name:
            continue
        # 10) If the API name contains what the user typed (case-insensitive), pick the first match
        if q_lower in name.lower():
            match = s
            break
    # 11) If no match found, let the user know
    if match is None:
        messages.error(request,f"No servant found for {query_name}. Try a more exact name.")
        return redirect("servant-list")
    # 12) Map API fields to our model fields (null-safe with .get())
    name = match.get("name")
    class_name = match.get("className")
    rarity = match.get("rarity",0)
    # 13) Noble Phantasm list may be empty or missing; grab first NP name safely
    np_list =match.get("noblePhantasms") or []
    np_name = (np_list[0].get("name") if np_list and isinstance(np_list[0],dict)else None) 
    # 13b) Image URL (first face we can find)
    image_url = _first_face_url(match)
    
    # 14) Use update_or_create so re-imports don’t duplicate; (your unique key is name)
    obj, created =Servant.objects.update_or_create(
        # lookup by unique name
        name=name,
        defaults={
            # update/save class
            "class_name":class_name,
            # update/save rarity
            "rarity":rarity,
            # update/save NP name
            "np_name":np_name,
            "image_url": image_url,
        },
    )

    # 15) Tell the user what happened and go back to the list
    messages.success(request, f'{"Summoned" if created else "Updated"} {obj.name} from the API.')
    return redirect("servant-list")

# Helper function to safely extract the first face image URL from a servant's API data:
def _first_face_url(match):
    #put the top dict your going to check to find the images
    faces = (match.get("extraAssets") or {}).get("faces") or {}
    return find_url(faces)  # Start the recursive search
#define a recusrive search to automaticaly check each nested dictionary for you:
def find_url(img):
    #check if its a string and starts with http(image url):
    if isinstance(img, str) and obj.startswith("http"):
        return img
    
    # If it's a dictionary, check all values
    if isinstance(img, dict):
        #loop over the values in the dict
        for v in img.values():
            #use the recusion to check the nested values untill you find one that start with http:
            result = find_url(v)
            if result:
                return result
                
    # If it's a list, check all items
    elif isinstance(img, list):
        #loop over the list
        for item in img:
            #use the recusion to check the nested values untill you find one that start with http:
            result = find_url(item)
            if result:
                return result
    #return nothing if the condition cant be met(startwith(http) and is a str):
    return None


#create a list of servants:
def servant_list(request):
    #store all the servants in a variable:
    servants = Servant.objects.all()
    return render(request,"logbook/servant_list.html",{"servants":servants})

# This view handles both displaying and processing the "Summon Servant" form
def servant_create(request):
    # If the user just clicked "Summon" (submitted the form)
    if request.method == "POST":
        # Fill the form with the data the user typed in
        form = ServantForm(request.POST)
        # Check if all fields are valid (non-empty, correct types, etc.)
        if form.is_valid():
            # Save the servant to the database (our local Chaldea records)
            form.save()
            # After summoning, send the user back to the list page
            return redirect("servant-list")
    # If the user is just visiting the page (GET request)
    else:
        # Create an empty form so the user can fill it out
        form = ServantForm()

    # Render the page using our form template and pass the form to it
    return render(request, "logbook/servant_form.html", {"form": form})

#This view handles existing servants:
def servant_update(request,pk):
    #find servant by its pk or show 404 not found"
    servant = get_object_or_404(Servant,pk=pk)
    #if the user submited the form:
    if request.method == "POST":
        #bind the form to the posted data and the existing instance(so we update not create):
        form = ServantForm(request.POST, instance=servant)
        #validate the user input(types,required fields,unique name):
        form.is_valid()
        #save changes to the same row in the database:
        form.save()
        #get a message saying if you successfuly saved the servant:
        messages.success(request, "Servant updated.")
        #after savng the form return to the list
        return redirect("servant-list")
    #show whats wrong when the save fails:
    else:
        messages.error(request, "Please fix the errors below.")
    form = ServantForm(instance=servant)
    #Render the same form template; pass a flag so we can change button text to “Update”:
    return render(request,"logbook/servant_form.html",{"form":form, "is_edit":True})
    
# Shows a confirm screen on GET; deletes on POST:
def servant_delete(request,pk):
    #fetch the exact servant or 404 if not found:
    servant = get_object_or_404(Servant,pk=pk)
    if request.method =="POST":
        #if the user confirmed delete the servant:
        servant.delete()
        #go back to the list after deletion:
        return redirect("servant-list")
    #For GET, show the confirmation page
    return render(request,"logbook/servant_confirm_delete.html",{"servant":servant})

            